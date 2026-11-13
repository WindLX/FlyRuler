"""CasADi符号图、native/C++/PX4源码与资源布局生成。

functions装配模型入口图，native_lowering与native_resources组织目标资源，
units发射C编译单元；native与project发射包装及工程源码。
compiler负责工具链、目标身份与构建编排，projects负责工程交付；artifacts只提供闭包机制。
纯数值叶子归_numeric，这些实现不作为用户构造接口。
"""
