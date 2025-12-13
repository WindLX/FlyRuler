import networkx as nx

from ..core import Mou, System
from ..core.exceptions import AlgebraicLoopError


class ExecutionGraph:
    """
    使用 NetworkX 构建计算图，处理拓扑排序和环检测。
    """

    def __init__(self, system: System[Mou]):
        self.system = system
        self.graph = nx.DiGraph()
        self._build_graph()

    def _build_graph(self):
        # 1. 添加所有节点
        for name, block in self.system.subsystems.items():
            self.graph.add_node(name, block=block)

        # 2. 添加边 (基于连接)
        for conn in self.system.connections:
            src_name = conn.src_block
            tgt_name = conn.tgt_block
            tgt_block = self.system.subsystems[tgt_name]

            is_direct_feedthrough = tgt_block.is_direct_feedthrough

            if is_direct_feedthrough:
                # 只有直通模块的连接才构成代数依赖
                self.graph.add_edge(src_name, tgt_name)
            else:
                # 对于非直通模块，我们在图中添加虚边或属性边用于可视化，
                # 但不用于拓扑排序。
                # 或者完全不加边，仅在数据流层面处理。
                pass

    def get_execution_order(self) -> list[str]:
        """
        获取 Block 的计算执行顺序 (Topological Sort)。
        """
        try:
            # NetworkX 的拓扑排序
            order = list(nx.topological_sort(self.graph))
            return order
        except nx.NetworkXUnfeasible:
            # 发现环
            self._handle_cycle()
            return []  # Unreachable

    def _handle_cycle(self):
        """
        详细报告代数环信息。
        """
        cycles = list(nx.simple_cycles(self.graph))
        msg = "Algebraic Loop(s) detected in the system:\n"
        for i, cycle in enumerate(cycles):
            path_str = " -> ".join(cycle) + " -> " + cycle[0]
            msg += f"  Loop {i+1}: {path_str}\n"

        msg += "\nSolution: Insert a Memory block or Delay block to break the loop."
        raise AlgebraicLoopError(msg, context="During execution order determination")

    # def draw(self, filename: str = "system_graph.svg"):
    #     """
    #     使用 pydot 绘制系统图，生成 PNG/PDF/SVG 等格式文件。
    #     需要安装 pydot（以及系统上安装 Graphviz）。
    #     """
    #     graph_dot = pydot.Dot(graph_type="digraph", rankdir="LR")

    #     # 添加节点，显示 block 类型信息以便调试
    #     for node, data in self.graph.nodes(data=True):
    #         block = data.get("block")
    #         block_label = block.__class__.__name__ if block is not None else ""
    #         label = f"{node}\\n{block_label}" if block_label else node
    #         pd_node = pydot.Node(
    #             name=str(node),
    #             label=label,
    #             shape="box",
    #             style="filled",
    #             fillcolor="lightblue",
    #         )
    #         graph_dot.add_node(pd_node)

    #     # 添加边（当前图中边表示代数依赖 / 直通）
    #     for src, tgt, edata in self.graph.edges(data=True):
    #         edge = pydot.Edge(str(src), str(tgt))
    #         graph_dot.add_edge(edge)

    #     # 根据扩展名选择输出方法
    #     ext = filename.split(".")[-1].lower()
    #     try:
    #         # 使用 pydot.write(format=...) 直接写入文件
    #         if ext in ("png", "pdf", "svg"):
    #             graph_dot.write(filename, format=ext)
    #         else:
    #             # 其他扩展或无扩展，写为 dot 文件
    #             with open(filename, "w", encoding="utf-8") as f:
    #                 f.write(graph_dot.to_string())
    #             print(f"[green]Graph saved to {filename}[/green]")
    #     except Exception as e:
    #         # 失败时回退为保存 dot 文件，方便用户手动渲染
    #         try:
    #             dotname = filename + ".dot"
    #             with open(dotname, "w", encoding="utf-8") as f:
    #                 f.write(graph_dot.to_string())
    #             print(
    #                 f"[yellow]Failed to write {filename} ({e}), dot saved to {dotname}[/yellow]"
    #             )
    #         except Exception as e2:
    #             print(f"[red]Failed to save graph: {e2}[/red]")

    # def draw(self, filename: str = "system_graph.svg"):
    #     """
    #     绘制详细的系统连接图。
    #     使用 Graphviz HTML-Like Labels 实现 Simulink 风格布局。
    #     """
    #     # 使用 ortho (折线) 风格
    #     graph_dot = pydot.Dot(graph_type="digraph", rankdir="LR", splines="ortho")

    #     # 设置全局字体
    #     graph_dot.set_node_defaults(fontname="Helvetica", fontsize="10")
    #     graph_dot.set_edge_defaults(fontname="Helvetica", fontsize="8")

    #     # --- 1. 绘制子模块 (Internal Blocks) ---
    #     for name, block in self.system.subsystems.items():
    #         # 准备颜色
    #         is_direct = block.is_direct_feedthrough
    #         bgcolor = "lightblue" if is_direct else "lightyellow"

    #         # --- 构建 HTML Label ---

    #         # 1. 输入端口列
    #         input_rows = ""
    #         for port in block.inputs:
    #             safe_port = html.escape(port)
    #             # 使用 ALIGN="LEFT" 让输入靠左
    #             input_rows += f'<TR><TD PORT="{safe_port}" BORDER="0" ALIGN="LEFT"><FONT POINT-SIZE="9">{safe_port}</FONT></TD></TR>'

    #         if not input_rows:
    #             input_rows = '<TR><TD BORDER="0"></TD></TR>'

    #         input_table = (
    #             f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="2">{input_rows}</TABLE>'
    #         )

    #         # 2. 输出端口列
    #         output_rows = ""
    #         for port in block.outputs:
    #             safe_port = html.escape(port)
    #             # 使用 ALIGN="RIGHT" 让输出靠右
    #             output_rows += f'<TR><TD PORT="{safe_port}" BORDER="0" ALIGN="RIGHT"><FONT POINT-SIZE="9">{safe_port}</FONT></TD></TR>'

    #         if not output_rows:
    #             output_rows = '<TR><TD BORDER="0"></TD></TR>'

    #         output_table = f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="2">{output_rows}</TABLE>'

    #         # 3. 中间内容 (标题 + 状态信息)
    #         block_type = block.__class__.__name__

    #         # 3.1 标题部分
    #         center_content = f'<B>{name}</B><BR/><FONT POINT-SIZE="8" COLOR="#555555">({block_type})</FONT>'

    #         # 3.2 状态信息收集
    #         state_lines = []

    #         # 连续状态 (Continuous States) - 蓝色
    #         if block.states:
    #             # 格式: "name(shape)"
    #             s_items = []
    #             for k, v in block.states.items():
    #                 # 简化 shape 显示: (3,) -> (3)
    #                 shape_str = str(v.shape).replace(",)", ")")
    #                 s_items.append(f"{html.escape(k)}{shape_str}")

    #             s_info = ", ".join(s_items)
    #             # 换行处理：如果状态太多，可能需要截断或换行，这里暂时直接显示
    #             state_lines.append(
    #                 f'<FONT COLOR="#0000AA" POINT-SIZE="8">x: {s_info}</FONT>'
    #             )

    #         # 离散状态 (Discrete States) - 紫色
    #         if hasattr(block, "discrete_states") and block.discrete_states:
    #             d_items = []
    #             for k, v in block.discrete_states.items():
    #                 shape_str = str(v.shape).replace(",)", ")")
    #                 d_items.append(f"{html.escape(k)}{shape_str}")

    #             d_info = ", ".join(d_items)
    #             state_lines.append(
    #                 f'<FONT COLOR="#800080" POINT-SIZE="8">xd: {d_info}</FONT>'
    #             )

    #         # 如果存在状态，追加到中间内容
    #         if state_lines:
    #             # 添加一个水平分割线 (使用 HR 标签在 graphviz html 中可能不支持所有版本，用空行或者下划线代替)
    #             # 最简单是直接换行
    #             center_content += "<BR/>" + "<BR/>".join(state_lines)

    #         # 组装中间单元格内容
    #         center_cell = center_content

    #         # 4. 组装主表格
    #         label_html = (
    #             f'<<TABLE BORDER="0" CELLBORDER="1" CELLSPACING="0" CELLPADDING="4" BGCOLOR="{bgcolor}">'
    #             f"<TR>"
    #             f'<TD BORDER="0">{input_table}</TD>'
    #             f'<TD BORDER="0" ALIGN="CENTER">{center_cell}</TD>'
    #             f'<TD BORDER="0">{output_table}</TD>'
    #             f"</TR>"
    #             f"</TABLE>>"
    #         )

    #         node = pydot.Node(
    #             name=name,
    #             label=label_html,
    #             shape="plain",
    #         )
    #         graph_dot.add_node(node)

    #     # --- 2. 绘制 System 边界输入 (System Inputs) ---
    #     for alias, (tgt_blk, tgt_port) in self.system._input_map.items():
    #         src_node_name = f"SYS_IN_{alias}"
    #         # 输入节点保持简单
    #         src_node = pydot.Node(
    #             name=src_node_name,
    #             label=alias,
    #             shape="rarrow",
    #             style="filled",
    #             fillcolor="lightgreen",
    #             margin="0.1",
    #         )
    #         graph_dot.add_node(src_node)

    #         # 连线: 这里的 tgt_port 必须与 HTML 中的 PORT="..." 对应
    #         edge = pydot.Edge(
    #             src_node_name,
    #             f"{tgt_blk}:{tgt_port}",  # Graphviz 会自动寻找 HTML Label 中名为 tgt_port 的 TD
    #             color="green",
    #             penwidth="1.5",
    #         )
    #         graph_dot.add_edge(edge)

    #     # --- 3. 绘制 System 边界输出 (System Outputs) ---
    #     for alias, (src_blk, src_port) in self.system._output_map.items():
    #         tgt_node_name = f"SYS_OUT_{alias}"
    #         tgt_node = pydot.Node(
    #             name=tgt_node_name,
    #             label=alias,
    #             shape="rarrow",
    #             style="filled",
    #             fillcolor="orange",
    #             margin="0.1",
    #         )
    #         graph_dot.add_node(tgt_node)

    #         edge = pydot.Edge(
    #             f"{src_blk}:{src_port}", tgt_node_name, color="orange", penwidth="1.5"
    #         )
    #         graph_dot.add_edge(edge)

    #     # --- 4. 绘制内部连接 (Internal Connections) ---
    #     for conn in self.system.connections:
    #         src_blk = conn.src_block
    #         src_port = conn.src_port
    #         tgt_blk = conn.tgt_block
    #         tgt_port = conn.tgt_port

    #         target_block_obj = self.system.subsystems.get(tgt_blk)
    #         # 默认认为是直通，除非显式标记为 False
    #         is_direct = getattr(target_block_obj, "is_direct_feedthrough", True)

    #         style = "solid"
    #         color = "black"
    #         penwidth = "1.0"

    #         if not is_direct:
    #             style = "dashed"
    #             color = "blue"
    #             penwidth = "1.2"

    #         edge = pydot.Edge(
    #             f"{src_blk}:{src_port}",
    #             f"{tgt_blk}:{tgt_port}",
    #             style=style,
    #             color=color,
    #             penwidth=penwidth,
    #             arrowsize="0.8",
    #         )
    #         graph_dot.add_edge(edge)

    #     # --- 5. 保存文件 ---
    #     try:
    #         ext = filename.split(".")[-1].lower()
    #         if ext in ("png", "pdf", "svg"):
    #             graph_dot.write(filename, format=ext)
    #             print(f"[green]✔ Graph saved successfully to: {filename}[/green]")
    #         else:
    #             with open(filename, "w", encoding="utf-8") as f:
    #                 f.write(graph_dot.to_string())
    #             print(f"[green]✔ DOT file saved to: {filename}[/green]")
    #     except Exception as e:
    #         print(f"[red]✘ Failed to save graph '{filename}': {e}[/red]")
    #         try:
    #             backup_name = filename + ".dot"
    #             with open(backup_name, "w", encoding="utf-8") as f:
    #                 f.write(graph_dot.to_string())
    #             print(
    #                 f"[yellow]  ➜ Raw DOT definition saved to: {backup_name}[/yellow]"
    #             )
    #         except Exception:
    #             pass
