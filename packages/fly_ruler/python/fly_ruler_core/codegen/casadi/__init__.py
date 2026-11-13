"""CasADi 的符号图、资源 lowering 与 C 工程生成实现。

functions 装配模型入口图；resources 与 native_lowering 组织目标资源访问；
units 发射 C 编译单元；native 与 project 发射包装及工程源码。
当前 builder 执行外部 CMake 进程，发布、锁与闭包复制由 artifacts 负责。
这些实现不作为用户构造接口，目标请求使用 targets，生成入口使用 compiler/projects。
"""
