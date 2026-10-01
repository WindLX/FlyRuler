"""生成 Python 后端模块。

公开编译器在三种后端方言中选择一种。内部使用者应直接构造
`_PythonModuleGenerator`，不要继承它；算子语法属于相邻的 lowering 模块。
"""

__all__: list[str] = []
