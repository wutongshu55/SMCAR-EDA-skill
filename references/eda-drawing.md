# EDA 画板工作流（原理图绘制 / 连线 / 导出）— easyeda-cli 驱动

> 本流程用于"画板"：在嘉立创EDA专业版里放置元件、连线、导出 PNG。由宿主 Agent 按本文件驱动 `easyeda-cli` 执行。
> **分析/审查**用不打开画布即可（见 SKILL 主流程）；**画板**才需要编辑器窗口。
> 已在真实「555 呼吸灯板」上跑通（建图 + 修复连通，9 网全对）。

## 0. 环境检测（必做，别猜路径）
```bash
bash scripts/detect-easyeda-cli.sh --doctor     # 或在 PowerShell 用 detect-easyeda-cli.ps1
```
看 `ok / connected / versionMatch`；`command` 记作 `lceda-pro` 或 `easyeda-pro`（后续用它）。

## 1. 打开工程会话
```bash
lceda-pro open --path "<工程目录>/<工程名>.eprj3"   # 返回 sessionId
lceda-pro session list                              # origin=user 的窗口别关
```
> `open` 必须指向 `.eprj3` 文件本身（不是父目录）。

## 2. 打开原理图页（每次 invoke 都要重开，状态不跨调用）
```javascript
const s = await eda.dmt_Schematic.getAllSchematicsInfo();
// 页 UUID 在 s[0].page[0].uuid（不是 s[0].uuid，那是 Schematic uuid）
const pg = s[0].page[0].uuid;
await eda.dmt_EditorControl.openDocument(pg);
await new Promise(r=>setTimeout(r,1500));
```

## 3. 读元件 / 引脚（画板前先看清现状）
```javascript
const comps = await eda.sch_PrimitiveComponent.getAll();
// 每个 c: getState_ComponentType()(sheet/part/netflag)、getState_Designator()、
//        getState_X/Y()、getState_Rotation()、getState_PrimitiveId()
const part = comps.find(c=>c.getState_ComponentType()==='part');
const pins = await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(part.getState_PrimitiveId());
// pin: getState_X()/getState_Y() 为引脚电气点绝对坐标（引脚名/号可能返回空）
```

## 4. 放置元件
```javascript
const dev = (await eda.lib_Device.search("<精确型号>"))[0]; // 搜到第一个别直接用，核对引脚数！
const c = await eda.sch_PrimitiveComponent.create(dev, <x>, <y>);
await eda.sch_PrimitiveComponent.modify(c.getState_PrimitiveId(), {designator:"<位号>"});
const n = (await eda.sch_PrimitiveComponent.getAllPinsByPrimitiveId(c.getState_PrimitiveId())).length;
return {pinCount:n}; // 普通阻容应为 2 脚，排阻/网络电阻别放错
```

## 5. 连线（两种方式）

### 方式A：网络标签（推荐，最稳）
在**引脚电气点坐标**放网络标签即连通（同名网络全局同网）：
```javascript
await eda.sch_PrimitiveComponent.createNetFlag('Power','VCC',  <pinX>,<pinY>,0,false);
await eda.sch_PrimitiveComponent.createNetFlag('Ground','GND', <pinX>,<pinY>,0,false);
```
⚠️ **坑**：旧/多余标签若残留在相邻引脚坐标会短路（把不同网络并到一起）。**重连前先删净现有 netflag**：
```javascript
const cs = await eda.sch_PrimitiveComponent.getAll();
for (const c of cs){ if (c.getState_ComponentType()==='netflag')
  await eda.sch_PrimitiveComponent.delete(c.getState_PrimitiveId()); }
```
若重连后网表网络被"吞并"（如 GND 混入 VBUS），几乎都是残留标签重叠——先清后建即可。

### 方式B：导线
```javascript
await eda.sch_PrimitiveWire.create([[x1,y1,x2,y2],[x2,y2,x3,y3]], '网络名');
```
导线端点=电气点；不同网络导线**端点不要重合**否则被合并。

## 6. 导出 PNG / 网表验证
```javascript
// PNG（File→base64）
const png = await eda.sch_ManufactureData.getPngFile('sch.png',{width:1600});
const b64 = await new Promise(res=>{const r=new FileReader();r.onload=()=>res(String(r.result).split(',')[1]||'');r.readAsDataURL(png);});
return {b64};
```
网表导出用 `scripts/export_from_eda.py --session <id>`（内部调 `getNetlistFile`）。
> ⚠️ `eda.sch_Netlist.getNetlist()` 在本机会拖垮服务（SERVER_SHUTTING_DOWN），**不要用**；用 `getNetlistFile` 或读 `pinInfoMap.net`。

## 7. 保存
`.eprj3` 为文件夹工程，与编辑器**两向同步**：编辑器内修改实时落盘；无需额外 save。

## 坐标硬事实 / 反模式
- 1 单位 = 10mil ≈ 0.254mm；A4 图框宽≈1170、高≈825。
- 元件 `rotation=0` 时：引脚绝对坐标 = 元件坐标 + 符号局部坐标。
- 网络标签放置点 = 引脚电气点（偏移为 0，已实测）。
- ❌ 反复 modify 搬元件 → 引脚漂移、连线落空；✅ 先分区规划一次放好。
- ❌ 毫米值当坐标 → 元件挤在左下角重叠。
- ❌ 搜到第一个结果就放 → 放成排阻/网络电阻。

## 真实案例
「555 呼吸灯板」通过本流程：用 easyeda-cli 打开工程 → 读 14 元件/引脚坐标 → 清 35 个错误标签 →
按正确拓扑在引脚坐标重放 41 个网络标签（TP4056 CE 接 VBUS）→ 导出网表复验 **9 网全对** → 导出 PNG。