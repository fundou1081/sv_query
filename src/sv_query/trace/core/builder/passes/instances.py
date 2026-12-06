from __future__ import annotations

import logging
from typing import Any

from ...._safe import safe_attr, safe_str
from ..context import GraphBuildContext

logger = logging.getLogger(__name__)


def _all_top_instances(adapter) -> list[tuple[str, Any]]:
    """所有顶层实例 (name, symbol), 供全设计 walk。

    来源: SemanticAdapter 的 root.topInstances (elaborated)。取不到就返回空,
    由调用方决定是否降级 (本函数不静默造假)。
    """
    root = getattr(adapter, "_root", None)
    if root is None:
        logger.warning("adapter 没有 _root, 无法枚举顶层实例")
        return []
    tops = []
    for top in getattr(root, "topInstances", []) or []:
        try:
            name = str(getattr(top, "name", ""))
        except (UnicodeDecodeError, TypeError) as e:
            logger.debug("top instance 名字不可读, 跳过: %s", e)
            continue
        if name:
            tops.append((name, top))
    return tops


def configure_instance_paths(ctx: GraphBuildContext) -> list[tuple[str, Any]]:
    """[Phase 4 2026-07-11] Walk target instance tree, configure extractors.

    Builds a list of (instance_path, instance_symbol) pairs for all instances
    within the user-specified target. Passes to DriverExtractor so signal
    IDs include full instance paths.

    [iter_113 修复] generate 分支必须真正下钻到 entry 内的实例:
    旧实现 GenerateBlockArray → walk(entry=GenerateBlock, path), 而 walk 只认
    safe_attr(inst, "body", []) — GenerateBlockSymbol 是 scope 无 .body → 永不下钻 → generate 内
    实例 (cordic.genblk1[i].U / toplevel.u_cla.generators[i].u_cell4) 从未进
    driver paths → 实例内部逻辑 (always/assign) 零提取 (CLA 摸底缺口:
    toplevel.cout 无驱动; inst==type 时 connection 侧再叠递归假节点)。
    iter_109 的 get_modules collect_instances 只覆盖无-target 旧路径。

    修复: generate 块内实例用 child.hierarchicalPath 作为完整路径 (pyslang
    自动带 target 前缀 + generate 块名/索引, 如 'cordic.genblk1[0].U' /
    'toplevel.u_cla.generators[2].u_cell4') — 与 connection extractor
    (get_module_instances hp 路径) 命名一致, 两边节点才对得上。
    """
    try:
        # [iter_272] 无 target → walk **所有** top 的实例树 (全设计视图);
        # 有 target → 只 walk 该子树 (单模块调试)。
        if not ctx.target_module:
            roots = _all_top_instances(ctx.adapter)
        else:
            target_top = find_target_top(ctx.adapter, ctx.target_module)
            if target_top is None:
                return
            roots = [(ctx.target_module, target_top)]

        if not roots:
            return

        paths = []

        def walk(inst, path):
            paths.append((path, inst))
            body = getattr(inst, 'body', None)
            if body is None:
                return
            try:
                for child in body:
                    kind = str(getattr(child, 'kind', ''))
                    # [iter_112] 门级原语是叶子, 不进 driver paths
                    if 'PrimitiveInstance' in kind:
                        continue
                    # [GAP-2] InstanceArray 含 'Instance' 子串, 须先于普通实例
                    if 'GenerateBlockArray' in kind:
                        entries = getattr(child, 'entries', None) or list(child)
                        for entry in entries:
                            if 'GenerateBlock' in str(getattr(entry, 'kind', '')):
                                _walk_gen_block(entry)
                    elif 'GenerateBlock' in kind:
                        _walk_gen_block(child)
                    elif 'InstanceArray' in kind:
                        # 数组实例元素各有独立 hp (含 [k]) — 逐个下钻
                        elements = getattr(child, 'elements', None) or list(child)
                        for elem in elements:
                            if 'Instance' in str(getattr(elem, 'kind', '')) \
                                    and 'PrimitiveInstance' not in str(getattr(elem, 'kind', '')):
                                _walk_inst(elem)
                    elif 'Instance' in kind:
                        try:
                            name = str(child.name)
                        except Exception:
                            name = '_anon'
                        walk(child, f"{path}.{name}")
            except Exception as e:
                logger.warning("gen_block 映射写入失败: %s", e)

        def _hp(child):
            """generate 块内实例的完整路径 (hp, 含 generate 块名+索引)."""
            try:
                hp = getattr(child, 'hierarchicalPath', None)
                if hp:
                    return str(hp)
            except (UnicodeDecodeError, TypeError) as e:
                logger.debug("%s: 忽略 (UnicodeDecodeError, TypeError): %s", __name__, e)
            try:
                return f"{getattr(child, 'name', '_anon')}"
            except Exception:
                return '_anon'

        def _walk_inst(inst_sym):
            """用 hp 路径下钻实例 (generate entry 内 / 数组元素)."""
            walk(inst_sym, _hp(inst_sym))

        def _walk_gen_block(block):
            """下钻 GenerateBlock(Array entry) 的实例 children (含嵌套 generate).

            GenerateBlockSymbol 是 semantic scope, 直接 __iter__ 得成员;
            实例用其 hierarchicalPath (如 'cordic.genblk1[0].U') 全路径,
            不再拼 path.name (会丢 generate 块名/索引段)。
            """
            try:
                for sub in block:
                    sk = str(getattr(sub, 'kind', ''))
                    if 'PrimitiveInstance' in sk:
                        continue
                    if 'InstanceArray' in sk:
                        elements = getattr(sub, 'elements', None) or list(sub)
                        for elem in elements:
                            if 'Instance' in str(getattr(elem, 'kind', '')) \
                                    and 'PrimitiveInstance' not in str(getattr(elem, 'kind', '')):
                                _walk_inst(elem)
                    elif 'GenerateBlockArray' in sk:
                        for entry in (getattr(sub, 'entries', None) or list(sub)):
                            if 'GenerateBlock' in str(getattr(entry, 'kind', '')):
                                _walk_gen_block(entry)
                    elif 'GenerateBlock' in sk:
                        _walk_gen_block(sub)
                    elif 'Instance' in sk:
                        _walk_inst(sub)
            except Exception as e:
                logger.warning("generate 块下钻失败: %s", e)

        for root_name, root_sym in roots:
            walk(root_sym, root_name)


        ctx.instance_paths = list(paths)
        # Pass to DriverExtractor
        driver = (ctx.extractors or {}).get('driver')
        if driver is not None and hasattr(driver, 'set_instance_paths'):
            driver.set_instance_paths(paths)

        from ...compiler import is_quiet
        if not is_quiet():                      # [iter_202] --quiet 必须真的安静
            import sys
            print(
                f"[Phase 4] target={ctx.target_module!r}: "
                f"configured {len(paths)} instance paths for DriverExtractor",
                file=sys.stderr,
            )
        return list(paths)
    except Exception as e:
        # [P0 核实 2026-08-29] 失败显式记录 (原 print 调试残留)
        logger.warning("_configure_instance_paths failed: %s", e)
        return []


def find_target_top(adapter, target_module: str):
    """[Phase 4 2026-07-11] Find target in topInstances."""
    try:
        # [D5] v11 always has topInstances on RootSymbol
        root = adapter.root
        if not root or not root.topInstances:
            return None
        for top in root.topInstances:
            try:
                if str(safe_str(safe_attr(top, "name", ""))) == target_module:
                    return top
            except Exception:
                continue
    except Exception as e:
        logger.warning("generate 遍历失败: %s", e)
    return None


