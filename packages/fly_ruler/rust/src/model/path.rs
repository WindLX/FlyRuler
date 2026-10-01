//! 路径格式工具 —— 路径字符串约定的唯一事实源。
//!
//! # 路径格式约定
//!
//! FlyRuler 使用双分隔符的路径方案来标识拓扑层次中的块、系统与
//! 端口：
//!
//! | 分隔符 | 含义 | 示例 |
//! |-----------|---------|---------|
//! | `"."`     | 系统/块层次 | `"Root.plant.controller"` |
//! | `"::"`    | 所属者到端口的从属关系 | `"Root.plant::x"` |
//!
//! 完整端口路径形如 `{BlockPath}::{PortName}`，例如：
//! - 块端口：`"Root.plant::x"`（块 `Root.plant` 上的端口 `x`）
//! - 系统端口：`"Root::u"`（根系统上的端口 `u`）
//!
//! # 用法
//!
//! 本模块提供**纯自由函数** —— 不依赖 SlotMap 或 Topology。
//! 各层都可使用：FFI builder（此时 PortId/BlockId 尚不存在）、
//! 编译器各 pass（基于字符串键的 IR 工作）以及 Topology 路径解析器
//! （后者额外提供基于 SlotMap 的父级遍历）。

// ---- constants ---------------------------------------------------------

/// 系统/块层次之间的分隔符。
///
/// 示例：`"Root.plant.controller"` —— 每段是一个系统或块名。
pub const BLOCK_SEPARATOR: &str = ".";

/// 所属者路径与端口名之间的分隔符。
///
/// 示例：`"Root.plant::x"` —— 所属者为 `"Root.plant"`，端口为 `"x"`。
pub const PORT_SEPARATOR: &str = "::";

/// 路径层次中根系统的名称。
pub const ROOT_NAME: &str = "Root";

// ---- constructors ------------------------------------------------------

/// 由父路径与块键构造块路径。
///
/// ```text
/// make_block_path("Root", "plant")       → "Root.plant"
/// make_block_path("Root.SubSys", "gain") → "Root.SubSys.gain"
/// ```
pub fn make_block_path(parent_path: &str, block_key: &str) -> String {
    let mut s = String::with_capacity(parent_path.len() + BLOCK_SEPARATOR.len() + block_key.len());
    s.push_str(parent_path);
    s.push_str(BLOCK_SEPARATOR);
    s.push_str(block_key);
    s
}

/// 由所属者路径与端口名构造端口路径。
///
/// ```text
/// make_port_path("Root.plant", "x") → "Root.plant::x"
/// make_port_path("Root", "u")       → "Root::u"
/// ```
pub fn make_port_path(owner_path: &str, port_name: &str) -> String {
    let mut s = String::with_capacity(owner_path.len() + PORT_SEPARATOR.len() + port_name.len());
    s.push_str(owner_path);
    s.push_str(PORT_SEPARATOR);
    s.push_str(port_name);
    s
}

// ---- parsers -----------------------------------------------------------

/// 提取端口名（最后一个 `"::"` 之后的段）。
///
/// ```text
/// port_name("Root.plant::x") → "x"
/// port_name("Root::u")       → "u"
/// port_name("x")             → "x"   (no separator)
/// ```
pub fn port_name(path: &str) -> &str {
    path.rsplit_once(PORT_SEPARATOR)
        .map(|(_, name)| name)
        .unwrap_or(path)
}

/// 提取所属者路径（最后一个 `"::"` 之前的全部内容）。
///
/// ```text
/// owner_path("Root.plant::x") → Some("Root.plant")
/// owner_path("Root::u")       → Some("Root")
/// owner_path("x")             → None    (no separator)
/// ```
pub fn owner_path(path: &str) -> Option<&str> {
    path.rsplit_once(PORT_SEPARATOR).map(|(owner, _)| owner)
}

/// 提取块内局部名（最后一个 `"."` 之后的段）。
///
/// ```text
/// block_local_name("Root.plant")         → "plant"
/// block_local_name("Root.SubSys.gain")   → "gain"
/// block_local_name("Root")              → "Root"
/// ```
pub fn block_local_name(path: &str) -> &str {
    path.rsplit_once(BLOCK_SEPARATOR)
        .map(|(_, name)| name)
        .unwrap_or(path)
}

/// 把端口路径拆分为 `(owner_path, port_name)`。
///
/// ```text
/// split_port_path("Root.plant::x") → Some(("Root.plant", "x"))
/// split_port_path("Root::u")       → Some(("Root", "u"))
/// split_port_path("x")             → None   (no separator)
/// ```
pub fn split_port_path(path: &str) -> Option<(&str, &str)> {
    path.rsplit_once(PORT_SEPARATOR)
}

/// 由完整路径构建便于显示的全限定名。
///
/// 去掉 `"Root."` 前缀，并用 `"."` 连接剩余层次。
///
/// ```text
/// qualified_name("Root.plant::x")       → "plant.x"
/// qualified_name("Root::u")             → "u"
/// qualified_name("Root.outer.inner::x") → "outer.inner.x"
/// ```
pub fn qualified_name(path: &str) -> String {
    let Some((owner, name)) = path.rsplit_once(PORT_SEPARATOR) else {
        return port_name(path).to_string();
    };
    let mut parts: Vec<&str> = owner.split(BLOCK_SEPARATOR).collect();
    if parts.first() == Some(&ROOT_NAME) {
        parts.remove(0);
    }
    if parts.is_empty() {
        name.to_string()
    } else {
        let mut s = String::new();
        s.push_str(&parts.join(BLOCK_SEPARATOR));
        s.push_str(BLOCK_SEPARATOR);
        s.push_str(name);
        s
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // ---- constructor tests ------------------------------------------

    #[test]
    fn test_make_block_path_root() {
        assert_eq!(make_block_path("Root", "plant"), "Root.plant");
    }

    #[test]
    fn test_make_block_path_nested() {
        assert_eq!(make_block_path("Root.SubSys", "gain"), "Root.SubSys.gain");
    }

    #[test]
    fn test_make_port_path_block() {
        assert_eq!(make_port_path("Root.plant", "x"), "Root.plant::x");
    }

    #[test]
    fn test_make_port_path_system() {
        assert_eq!(make_port_path("Root", "u"), "Root::u");
    }

    #[test]
    fn test_make_port_path_nested() {
        assert_eq!(
            make_port_path("Root.outer.inner", "in0"),
            "Root.outer.inner::in0"
        );
    }

    // ---- parser tests: port_name ------------------------------------

    #[test]
    fn test_port_name_block_port() {
        assert_eq!(port_name("Root.plant::x"), "x");
    }

    #[test]
    fn test_port_name_system_port() {
        assert_eq!(port_name("Root::u"), "u");
    }

    #[test]
    fn test_port_name_no_separator() {
        assert_eq!(port_name("x"), "x");
    }

    #[test]
    fn test_port_name_plain() {
        assert_eq!(port_name("some_plain_name"), "some_plain_name");
    }

    // ---- parser tests: owner_path -----------------------------------

    #[test]
    fn test_owner_path_block_port() {
        assert_eq!(owner_path("Root.plant::x"), Some("Root.plant"));
    }

    #[test]
    fn test_owner_path_system_port() {
        assert_eq!(owner_path("Root::u"), Some("Root"));
    }

    #[test]
    fn test_owner_path_no_separator() {
        assert_eq!(owner_path("x"), None);
    }

    // ---- parser tests: block_local_name ----------------------------

    #[test]
    fn test_block_local_name_simple() {
        assert_eq!(block_local_name("Root.plant"), "plant");
    }

    #[test]
    fn test_block_local_name_nested() {
        assert_eq!(block_local_name("Root.SubSys.gain"), "gain");
    }

    #[test]
    fn test_block_local_name_root() {
        assert_eq!(block_local_name("Root"), "Root");
    }

    #[test]
    fn test_block_local_name_no_dot() {
        assert_eq!(block_local_name("some_block"), "some_block");
    }

    // ---- parser tests: split_port_path ------------------------------

    #[test]
    fn test_split_port_path_normal() {
        assert_eq!(split_port_path("Root.plant::x"), Some(("Root.plant", "x")));
    }

    #[test]
    fn test_split_port_path_root() {
        assert_eq!(split_port_path("Root::u"), Some(("Root", "u")));
    }

    #[test]
    fn test_split_port_path_no_separator() {
        assert_eq!(split_port_path("x"), None);
    }

    // ---- parser tests: qualified_name -------------------------------

    #[test]
    fn test_qualified_name_block_port() {
        assert_eq!(qualified_name("Root.plant::x"), "plant.x");
    }

    #[test]
    fn test_qualified_name_system_port() {
        assert_eq!(qualified_name("Root::u"), "u");
    }

    #[test]
    fn test_qualified_name_nested() {
        assert_eq!(qualified_name("Root.outer.inner::x"), "outer.inner.x");
    }

    #[test]
    fn test_qualified_name_no_port_sep() {
        // Falls back to port_name
        assert_eq!(qualified_name("x"), "x");
    }
}
