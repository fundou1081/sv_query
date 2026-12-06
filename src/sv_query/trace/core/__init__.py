# ==============================================================================
# sv_query.trace.core - 统一查询入口
# ==============================================================================

# 也导出 base 模块
# [iter_174] legacy adapter 层 (base.py: ASTWalker/PyslangAdapter) 已移出 src/
from .connection_extractor import ConnectionExtractor
from .driver_extractor import DriverExtractor
from .graph import (
    EdgeKind,
    GraphDiff,
    NodeKind,
    SignalGraph,
    TraceEdge,
    TraceNode,
    diff_graph,
    diff_reachability,
    forward_reachability,
)
from .graph_builder import GraphBuilder
from .query import (
    LoadChain,
    LoadTracer,
    ModuleConnections,
    ModuleTracer,
    SignalChain,
    SignalTracer,
)

__all__ = [
    # Graph Models
    "SignalGraph",
    "TraceNode",
    "TraceEdge",
    "NodeKind",
    "EdgeKind",
    # Graph Diff
    "GraphDiff",
    "diff_graph",
    "diff_reachability",
    "forward_reachability",
    # Builder
    "GraphBuilder",
    "DriverExtractor",
    "ConnectionExtractor",
    # Signal Query
    "SignalTracer",
    "SignalChain",
    # Load Query
    "LoadTracer",
    "LoadChain",
    # Module Query
    "ModuleTracer",
    "ModuleConnections",
    # Syntax Layer
]
