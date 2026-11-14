"""在本机浏览随 FlyRuler 发行的静态文档。

Examples:
    ```python
    import fly_ruler_docs as docs

    docs.serve()
    ```
"""

from .server import DocsServer, serve, start

__all__ = ["DocsServer", "serve", "start"]
