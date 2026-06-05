//! Path format utilities — the single source of truth for path string conventions.
//!
//! # Path Format Convention
//!
//! FlyRuler uses a two-separator path scheme to identify blocks, systems, and
//! ports in the topology hierarchy:
//!
//! | Separator | Meaning | Example |
//! |-----------|---------|---------|
//! | `"."`     | System/block hierarchy | `"Root.plant.controller"` |
//! | `"::"`    | Owner-to-port membership | `"Root.plant::x"` |
//!
//! A full port path has the shape `{BlockPath}::{PortName}`, e.g.:
//! - Block port: `"Root.plant::x"` (port `x` on block `Root.plant`)
//! - System port: `"Root::u"` (port `u` on the root system)
//!
//! # Usage
//!
//! This module provides **pure free functions** — no SlotMap or Topology
//! dependency.  It can be used by every layer: the FFI builder (before
//! PortId/BlockId exist), compiler passes (operating on string-keyed IR),
//! and the Topology path resolvers (which add SlotMap-based parent walking).

// ---- constants ---------------------------------------------------------

/// Separator between system/block hierarchy levels.
///
/// Example: `"Root.plant.controller"` — each segment is a system or block name.
pub const BLOCK_SEPARATOR: &str = ".";

/// Separator between an owner path and a port name.
///
/// Example: `"Root.plant::x"` — owner is `"Root.plant"`, port is `"x"`.
pub const PORT_SEPARATOR: &str = "::";

/// Name of the root system in the path hierarchy.
pub const ROOT_NAME: &str = "Root";

// ---- constructors ------------------------------------------------------

/// Construct a block path from a parent path and a block key.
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

/// Construct a port path from an owner path and a port name.
///
/// ```text
/// make_port_path("Root.plant", "x") → "Root.plant::x"
/// make_port_path("Root", "u")       → "Root::u"
/// ```
pub fn make_port_path(owner_path: &str, port_name: &str) -> String {
    let mut s =
        String::with_capacity(owner_path.len() + PORT_SEPARATOR.len() + port_name.len());
    s.push_str(owner_path);
    s.push_str(PORT_SEPARATOR);
    s.push_str(port_name);
    s
}

// ---- parsers -----------------------------------------------------------

/// Extract the port name (the segment after the last `"::"`).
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

/// Extract the owner path (everything before the last `"::"`).
///
/// ```text
/// owner_path("Root.plant::x") → Some("Root.plant")
/// owner_path("Root::u")       → Some("Root")
/// owner_path("x")             → None    (no separator)
/// ```
pub fn owner_path(path: &str) -> Option<&str> {
    path.rsplit_once(PORT_SEPARATOR).map(|(owner, _)| owner)
}

/// Extract the block-local name (the segment after the last `"."`).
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

/// Split a port path into `(owner_path, port_name)`.
///
/// ```text
/// split_port_path("Root.plant::x") → Some(("Root.plant", "x"))
/// split_port_path("Root::u")       → Some(("Root", "u"))
/// split_port_path("x")             → None   (no separator)
/// ```
pub fn split_port_path(path: &str) -> Option<(&str, &str)> {
    path.rsplit_once(PORT_SEPARATOR)
}

/// Build a display-friendly qualified name from a full path.
///
/// Drops the `"Root."` prefix and joins the remaining hierarchy with `"."`.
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
        assert_eq!(
            make_block_path("Root.SubSys", "gain"),
            "Root.SubSys.gain"
        );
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
        assert_eq!(
            split_port_path("Root.plant::x"),
            Some(("Root.plant", "x"))
        );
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
        assert_eq!(
            qualified_name("Root.outer.inner::x"),
            "outer.inner.x"
        );
    }

    #[test]
    fn test_qualified_name_no_port_sep() {
        // Falls back to port_name
        assert_eq!(qualified_name("x"), "x");
    }
}
