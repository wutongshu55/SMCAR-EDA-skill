#!/usr/bin/env python3
"""BOM 合规审查：检测非嘉立创基础库元件，并给出同参数基础库平替建议。

判定优先级：
- 若 BOM 行带 `PartClass`（来自嘉立创 JSON 网表的 JLCPCB Part Class）→ 以它为准：
  Basic/Preferred = 基础库；Extended/其它 = 非基础库。
- 否则回退到本地基础库清单 `jlc_basic_parts.csv` 按 LCSC 匹配。

分级：
- 非基础库且**有**基础库平替 → ERROR（可直接省贴片附加费）。
- 非基础库但**无**平替 → WARN（评估附加费或手工焊）。
"""


def find_replacement(comment, footprint, replace_map):
    c = (comment or "").strip()
    f = (footprint or "").strip()
    for r in replace_map:
        if r.get("From_Comment", "").strip() == c:
            ff = r.get("From_Footprint", "").strip()
            if not ff or ff == f:
                return r
    return None


def _class_is_basic(part_class):
    pc = (part_class or "").lower()
    if not pc:
        return None
    return ("basic" in pc) or ("preferred" in pc)


def _csv_is_basic(row):
    return str(row.get("IsBasic", "1")).strip() not in ("0", "false", "False", "")


def check_bom(bom_rows, basic_parts, replace_map):
    issues = []
    basic = non_basic = 0
    for row in bom_rows:
        lcsc = (row.get("LCSC") or row.get("lcsc") or "").strip()
        comment = row.get("Comment") or row.get("comment") or ""
        fp = row.get("Footprint") or row.get("footprint") or ""
        des = row.get("Designator") or row.get("designator") or ""
        part_class = row.get("PartClass") or ""
        rep = find_replacement(comment, fp, replace_map)

        # 1) 优先用真实 PartClass
        cls_basic = _class_is_basic(part_class)
        if cls_basic is not None:
            if cls_basic:
                basic += 1
            else:
                non_basic += 1
                msg = "%s (%s %s) 为 %s（非基础库）" % (des, comment, fp, part_class or "扩展库")
                if rep:
                    msg += "；建议平替基础库: %s %s (LCSC %s)" % (
                        rep.get("To_Comment"), rep.get("To_Footprint"), rep.get("To_LCSC"))
                else:
                    msg += "；无基础库平替，请评估打样贴片附加费或改手工焊"
                issues.append({"level": "error" if rep else "warn",
                               "designator": des, "message": msg, "replacement": rep})
            continue

        # 2) 回退：本地清单按 LCSC
        if not lcsc:
            issues.append({"level": "warn", "designator": des,
                           "message": "%s 缺少 LCSC 编号，无法确认是否基础库" % des})
            non_basic += 1
            continue
        info = basic_parts.get(lcsc)
        if info is None:
            non_basic += 1
            msg = "%s (%s %s) LCSC=%s 不在基础库清单" % (des, comment, fp, lcsc)
            if rep:
                msg += "；建议平替基础库: %s %s (LCSC %s)" % (
                    rep.get("To_Comment"), rep.get("To_Footprint"), rep.get("To_LCSC"))
            else:
                msg += "；无基础库平替，请评估打样贴片附加费或改手工焊"
            issues.append({"level": "error" if rep else "warn",
                           "designator": des, "message": msg, "replacement": rep})
        elif not _csv_is_basic(info):
            non_basic += 1
            msg = "%s LCSC=%s 标注为非基础库" % (des, lcsc)
            if rep:
                msg += "；建议 %s %s" % (rep.get("To_Comment"), rep.get("To_Footprint"))
            issues.append({"level": "warn", "designator": des, "message": msg, "replacement": rep})
        else:
            basic += 1
    return {"issues": issues, "total": len(bom_rows), "basic": basic, "nonBasic": non_basic}