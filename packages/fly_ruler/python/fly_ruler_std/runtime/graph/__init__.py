"""在浏览器中查看编译模型或磁盘产物的只读拓扑。

Examples:
    ```python
    from fly_ruler_std.runtime import graph

    graph.serve(model)
    ```
"""

from .server import GraphServer, serve, start

__all__ = ["GraphServer", "serve", "start"]
