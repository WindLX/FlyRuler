use std::fmt;

use serde::{Deserialize, Serialize};

/// 数值数据类型
///
/// 仅支持 Float, Bool 两种数据类型，用于描述变量和表达式的数值类型。
///
/// # 变体
///
/// - `Float` - 64 位浮点数 (双精度浮点数，默认类型)
/// - `Bool` - 布尔类型 (True/False)
///
/// # 例子
///
/// ```
/// use fly_ruler_core::types::basic::DType;
///
/// let dtype1 = DType::Float;
/// let dtype2 = DType::Bool;
/// assert_eq!(dtype1, DType::default());
/// ```
#[derive(Debug, Default, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum DType {
    /// 64 位浮点数
    #[default]
    Float,
    /// 布尔类型
    Bool,
}

impl fmt::Display for DType {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            DType::Float => write!(f, "Float"),
            DType::Bool => write!(f, "Bool"),
        }
    }
}

impl DType {
    /// 从字符串转换为 DType
    ///
    /// 支持 "Float" 和 "Bool" 两种字符串表示。
    /// # 参数
    /// - `s` - 输入字符串
    /// # 返回值
    /// - `Ok(DType)` - 转换成功
    /// - `Err(FlyRulerError)` - 转换失败，返回错误消息
    pub(crate) fn try_from_str(s: &str) -> Result<Self, crate::error::FlyRulerError> {
        match s {
            "Float" => Ok(DType::Float),
            "Bool" => Ok(DType::Bool),
            _ => Err(crate::error::FlyRulerError::InvalidDataType {
                data_type: s.to_string(),
            }),
        }
    }
}

/// 变量的形状 (维度)
///
/// 限制在 标量、向量、矩阵三种形状。用于描述变量在数据空间中的维度结构。
///
/// # 变体
///
/// - `Scalar` - 标量，表示单个数值，对应形状 (1, 1) 或 (1,)
/// - `Vector(usize)` - 向量，表示一维数组，对应形状 (N, 1) 或 (N,)，其中 N > 1
/// - `Matrix(usize, usize)` - 矩阵，表示二维数组，对应形状 (N, M)，其中 N > 1 或 M > 1
///
/// # 例子
///
/// ```
/// use fly_ruler_core::types::basic::Dimension;
///
/// let scalar = Dimension::Scalar();
/// let vector = Dimension::Vector(10);
/// let matrix = Dimension::Matrix(3, 4);
///
/// assert_eq!(scalar.num_elements(), 1);
/// assert_eq!(vector.num_elements(), 10);
/// assert_eq!(matrix.num_elements(), 12);
/// ```
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Dimension {
    /// 标量 (单个数值)
    Scalar(),
    /// 向量 (一维数组，长度为 N)
    Vector(usize),
    /// 矩阵 (二维数组，形状为 N×M)
    Matrix(usize, usize),
}

impl Dimension {
    /// 从 Rust 的 Vec<usize> 转换为 Dimension
    ///
    /// 会自动处理形状转换，单个元素的一维数组也视为标量。
    ///
    /// # 参数
    ///
    /// - `shape_vec` - 形状向量，支持 0D、1D、2D 维度
    ///
    /// # 返回值
    ///
    /// - `Ok(Dimension)` - 转换成功
    /// - `Err(FlyRulerError)` - 当维度大于 2D 时返回错误
    ///
    /// # 例子
    ///
    /// ```
    /// use fly_ruler_core::types::basic::Dimension;
    ///
    /// assert_eq!(Dimension::from_vec(&[]).unwrap(), Dimension::Scalar());
    /// assert_eq!(Dimension::from_vec(&[1]).unwrap(), Dimension::Scalar());
    /// assert_eq!(Dimension::from_vec(&[5]).unwrap(), Dimension::Vector(5));
    /// assert_eq!(Dimension::from_vec(&[3, 4]).unwrap(), Dimension::Matrix(3, 4));
    /// assert!(Dimension::from_vec(&[2, 3, 4]).is_err());
    /// ```
    pub(crate) fn try_from_vec(shape_vec: &[usize]) -> Result<Self, crate::error::FlyRulerError> {
        match shape_vec.len() {
            0 => Ok(Dimension::Scalar()),
            1 => {
                let size = shape_vec[0];
                if size == 1 {
                    Ok(Dimension::Scalar())
                } else {
                    Ok(Dimension::Vector(size))
                }
            }
            2 => Ok(Dimension::Matrix(shape_vec[0], shape_vec[1])),
            _ => Err(crate::error::FlyRulerError::InvalidDimension {
                dimension: shape_vec.len(),
            }),
        }
    }

    /// 将 Dimension 转换为 Vec<usize>
    ///
    /// 方便与后端 API 调用集成（例如 JAX、NumPy）。
    /// 标量会被转换为 `vec![1]`。
    ///
    /// # 返回值
    ///
    /// 返回形状向量，始终返回一维或二维的向量表示。
    ///
    /// # 例子
    ///
    /// ```
    /// use fly_ruler_core::types::basic::Dimension;
    ///
    /// assert_eq!(Dimension::Scalar().to_vec(), vec![1]);
    /// assert_eq!(Dimension::Vector(5).to_vec(), vec![5]);
    /// assert_eq!(Dimension::Matrix(3, 4).to_vec(), vec![3, 4]);
    /// ```
    pub(crate) fn to_vec(self) -> Vec<usize> {
        match self {
            Dimension::Scalar() => vec![1],
            Dimension::Vector(n) => vec![n],
            Dimension::Matrix(r, c) => vec![r, c],
        }
    }

    /// 获取元素总数
    ///
    /// # 返回值
    ///
    /// 返回维度中包含的元素总数。
    ///
    /// # 例子
    ///
    /// ```
    /// use fly_ruler_core::types::basic::Dimension;
    ///
    /// assert_eq!(Dimension::Scalar().num_elements(), 1);
    /// assert_eq!(Dimension::Vector(10).num_elements(), 10);
    /// assert_eq!(Dimension::Matrix(3, 5).num_elements(), 15);
    /// ```
    pub(crate) fn num_elements(&self) -> usize {
        match self {
            Dimension::Scalar() => 1,
            Dimension::Vector(n) => *n,
            Dimension::Matrix(r, c) => r * c,
        }
    }

    /// 检查两个维度是否兼容连接
    ///
    /// 两个维度兼容的条件：
    /// 1. 形状完全相同，或
    /// 2. 元素总数相同，且至少有一个是标量
    ///
    /// # 参数
    ///
    /// - `other` - 另一个维度
    ///
    /// # 返回值
    ///
    /// 如果两个维度兼容则返回 `true`，否则返回 `false`。
    ///
    /// # 例子
    ///
    /// ```
    /// use fly_ruler_core::types::basic::Dimension;
    ///
    /// let scalar = Dimension::Scalar();
    /// let vector = Dimension::Vector(5);
    /// let matrix = Dimension::Matrix(3, 4);
    /// let other_matrix = Dimension::Matrix(3, 4);
    ///
    /// assert!(scalar.is_compatible(&scalar));
    /// assert!(scalar.is_compatible(&vector));
    /// assert!(!vector.is_compatible(&matrix));
    /// assert!(matrix.is_compatible(&other_matrix));
    /// ```
    pub(crate) fn is_compatible(&self, other: &Dimension) -> bool {
        (self == other)
            || (self.num_elements() == other.num_elements()
                && (self == &Dimension::Scalar() || other == &Dimension::Scalar()))
    }
}

/// 流形定义
///
/// 表示多元形式下各种几何结构。在飞行控制系统中，用于表示各种运动学约束和姿态表示。
///
/// # 变体
///
/// - `Euclidean` - 欧几里得空间（默认），标准的向量空间
/// - `SO3` - 特殊正交群，可使用 unit quaternion 或 3×3 rotation matrix 存储，切空间为 3 维角速度
///
/// # 例子
///
/// ```
/// use fly_ruler_core::types::basic::Manifold;
///
/// let euclidean = Manifold::Euclidean;
/// let rotation = Manifold::SO3;
///
/// assert_eq!(Manifold::default(), Manifold::Euclidean);
/// ```
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Manifold {
    Euclidean,
    SO3,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum SO3Representation {
    Quaternion,
    RotationMatrix,
}

impl fmt::Display for SO3Representation {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            SO3Representation::Quaternion => write!(f, "Quaternion"),
            SO3Representation::RotationMatrix => write!(f, "RotationMatrix"),
        }
    }
}

impl fmt::Display for Manifold {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Manifold::Euclidean => write!(f, "Euclidean"),
            Manifold::SO3 => write!(f, "SO3"),
        }
    }
}

impl Manifold {
    pub(crate) fn try_from_str(s: &str) -> Result<Self, crate::error::FlyRulerError> {
        match s {
            "Euclidean" => Ok(Manifold::Euclidean),
            "SO3" => Ok(Manifold::SO3),
            _ => Err(crate::error::FlyRulerError::InvalidManifold {
                message: format!(
                    "Unsupported manifold '{s}'. Supported manifolds are 'Euclidean' and 'SO3'."
                ),
            }),
        }
    }

    pub(crate) fn try_get_tangent_dim(
        &self,
        storage_dim: Dimension,
    ) -> Result<Dimension, crate::error::FlyRulerError> {
        match self {
            Manifold::Euclidean => Ok(storage_dim),
            Manifold::SO3 => self
                .try_get_so3_representation(storage_dim)
                .map(|_| Dimension::Vector(3)),
        }
    }

    pub(crate) fn try_get_so3_representation(
        &self,
        storage_dim: Dimension,
    ) -> Result<SO3Representation, crate::error::FlyRulerError> {
        match (self, storage_dim) {
            (Manifold::SO3, Dimension::Vector(4)) => Ok(SO3Representation::Quaternion),
            (Manifold::SO3, Dimension::Matrix(3, 3)) => Ok(SO3Representation::RotationMatrix),
            (Manifold::SO3, _) => Err(crate::error::FlyRulerError::InvalidManifold {
                message: format!(
                    "SO3 states must use dim=(4,) unit-quaternion or dim=(3, 3) rotation-matrix storage, got {storage_dim:?}."
                ),
            }),
            (Manifold::Euclidean, _) => Err(crate::error::FlyRulerError::InvalidManifold {
                message: "Euclidean states do not have an SO3 representation.".to_string(),
            }),
        }
    }
}

impl Default for Manifold {
    /// 默认流形为欧几里得空间
    fn default() -> Self {
        Manifold::Euclidean
    }
}

/// 输出依赖源分类 —— 决定 Phase 1（state-dependent）vs Phase 2（input-dependent）执行顺序。
///
/// 如果一个 output 的表达式路径中引用了当前 block 的 input，它被分类为 `Input`；
/// 否则仅依赖 state/param，被分类为 `State`，可在 Phase 1 任意顺序计算。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum OutputSource {
    /// 输出仅依赖 state/param —— 可在 Phase 1 计算。
    #[serde(rename = "state")]
    State,
    /// 输出依赖当前 input —— 必须在 Phase 2 按拓扑序计算。
    #[serde(rename = "input")]
    Input,
}

impl fmt::Display for OutputSource {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            OutputSource::State => write!(f, "State"),
            OutputSource::Input => write!(f, "Input"),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    // ============ Dimension::from_vec 测试 ============

    #[test]
    fn test_dimension_from_vec_empty() {
        let result = Dimension::try_from_vec(&[]);
        assert_eq!(result.unwrap(), Dimension::Scalar());
    }

    #[test]
    fn test_dimension_from_vec_single_one() {
        let result = Dimension::try_from_vec(&[1]);
        assert_eq!(result.unwrap(), Dimension::Scalar());
    }

    #[test]
    fn test_dimension_from_vec_single_n() {
        let result = Dimension::try_from_vec(&[5]);
        assert_eq!(result.unwrap(), Dimension::Vector(5));

        let result = Dimension::try_from_vec(&[100]);
        assert_eq!(result.unwrap(), Dimension::Vector(100));
    }

    #[test]
    fn test_dimension_from_vec_two_d() {
        let result = Dimension::try_from_vec(&[3, 4]);
        assert_eq!(result.unwrap(), Dimension::Matrix(3, 4));

        let result = Dimension::try_from_vec(&[10, 20]);
        assert_eq!(result.unwrap(), Dimension::Matrix(10, 20));
    }

    #[test]
    fn test_dimension_from_vec_too_many_dims() {
        let result = Dimension::try_from_vec(&[2, 3, 4]);
        assert!(result.is_err());

        let result = Dimension::try_from_vec(&[1, 2, 3, 4]);
        assert!(result.is_err());
    }

    // ============ Dimension::to_vec 测试 ============

    #[test]
    fn test_dimension_to_vec_scalar() {
        let dim = Dimension::Scalar();
        assert_eq!(dim.to_vec(), vec![1]);
    }

    #[test]
    fn test_dimension_to_vec_vector() {
        let dim = Dimension::Vector(5);
        assert_eq!(dim.to_vec(), vec![5]);

        let dim = Dimension::Vector(100);
        assert_eq!(dim.to_vec(), vec![100]);
    }

    #[test]
    fn test_dimension_to_vec_matrix() {
        let dim = Dimension::Matrix(3, 4);
        assert_eq!(dim.to_vec(), vec![3, 4]);

        let dim = Dimension::Matrix(10, 20);
        assert_eq!(dim.to_vec(), vec![10, 20]);
    }

    #[test]
    fn test_dimension_roundtrip_conversion() {
        let original = vec![3, 4];
        let dim = Dimension::try_from_vec(&original).unwrap();
        assert_eq!(dim.to_vec(), original);

        let original = vec![5];
        let dim = Dimension::try_from_vec(&original).unwrap();
        assert_eq!(dim.to_vec(), original);
    }

    // ============ Dimension::num_elements 测试 ============

    #[test]
    fn test_dimension_num_elements_scalar() {
        let dim = Dimension::Scalar();
        assert_eq!(dim.num_elements(), 1);
    }

    #[test]
    fn test_dimension_num_elements_vector() {
        let dim = Dimension::Vector(5);
        assert_eq!(dim.num_elements(), 5);

        let dim = Dimension::Vector(100);
        assert_eq!(dim.num_elements(), 100);

        let dim = Dimension::Vector(1);
        assert_eq!(dim.num_elements(), 1);
    }

    #[test]
    fn test_dimension_num_elements_matrix() {
        let dim = Dimension::Matrix(3, 4);
        assert_eq!(dim.num_elements(), 12);

        let dim = Dimension::Matrix(10, 20);
        assert_eq!(dim.num_elements(), 200);

        let dim = Dimension::Matrix(1, 1);
        assert_eq!(dim.num_elements(), 1);
    }

    // ============ Dimension::is_compatible 测试 ============

    #[test]
    fn test_dimension_is_compatible_same() {
        assert!(Dimension::Scalar().is_compatible(&Dimension::Scalar()));
        assert!(Dimension::Vector(5).is_compatible(&Dimension::Vector(5)));
        assert!(Dimension::Matrix(3, 4).is_compatible(&Dimension::Matrix(3, 4)));
    }

    #[test]
    fn test_dimension_is_compatible_different_same_elements() {
        // 标量与其他形状兼容（元素总数相同）
        assert!(Dimension::Scalar().is_compatible(&Dimension::Vector(1)));
        assert!(Dimension::Vector(1).is_compatible(&Dimension::Scalar()));
        assert!(Dimension::Scalar().is_compatible(&Dimension::Matrix(1, 1)));
        assert!(Dimension::Matrix(1, 1).is_compatible(&Dimension::Scalar()));
    }

    #[test]
    fn test_dimension_is_incompatible_different() {
        // 不兼容的情况
        assert!(!Dimension::Vector(5).is_compatible(&Dimension::Vector(10)));
        assert!(!Dimension::Vector(5).is_compatible(&Dimension::Matrix(2, 3)));
        assert!(!Dimension::Matrix(3, 4).is_compatible(&Dimension::Matrix(4, 3)));
        assert!(!Dimension::Matrix(2, 2).is_compatible(&Dimension::Vector(4)));
    }

    #[test]
    fn test_dimension_is_compatible_symmetric() {
        // 兼容性应该是对称的
        let dim1 = Dimension::Scalar();
        let dim2 = Dimension::Vector(1);
        assert_eq!(dim1.is_compatible(&dim2), dim2.is_compatible(&dim1));

        let dim1 = Dimension::Matrix(3, 4);
        let dim2 = Dimension::Matrix(3, 4);
        assert_eq!(dim1.is_compatible(&dim2), dim2.is_compatible(&dim1));
    }

    #[test]
    fn test_dimension_equality() {
        assert_eq!(Dimension::Scalar(), Dimension::Scalar());
        assert_eq!(Dimension::Vector(5), Dimension::Vector(5));
        assert_eq!(Dimension::Matrix(3, 4), Dimension::Matrix(3, 4));

        assert_ne!(Dimension::Scalar(), Dimension::Vector(1));
        assert_ne!(Dimension::Vector(5), Dimension::Vector(10));
    }

    #[test]
    fn test_dimension_debug() {
        let dim = Dimension::Scalar();
        assert_eq!(format!("{:?}", dim), "Scalar");

        let dim = Dimension::Vector(5);
        assert_eq!(format!("{:?}", dim), "Vector(5)");

        let dim = Dimension::Matrix(3, 4);
        assert_eq!(format!("{:?}", dim), "Matrix(3, 4)");
    }

    #[test]
    fn test_dimension_clone() {
        let dim1 = Dimension::Matrix(3, 4);
        let dim2 = dim1;
        assert_eq!(dim1, dim2);
    }

    #[test]
    fn test_so3_storage_representations_have_three_dimensional_tangents() {
        assert_eq!(
            Manifold::SO3
                .try_get_so3_representation(Dimension::Vector(4))
                .unwrap(),
            SO3Representation::Quaternion
        );
        assert_eq!(
            Manifold::SO3
                .try_get_so3_representation(Dimension::Matrix(3, 3))
                .unwrap(),
            SO3Representation::RotationMatrix
        );
        assert_eq!(
            Manifold::SO3
                .try_get_tangent_dim(Dimension::Vector(4))
                .unwrap(),
            Dimension::Vector(3)
        );
        assert_eq!(
            Manifold::SO3
                .try_get_tangent_dim(Dimension::Matrix(3, 3))
                .unwrap(),
            Dimension::Vector(3)
        );
    }

    #[test]
    fn test_so3_rejects_noncanonical_storage_shapes() {
        for dim in [
            Dimension::Vector(3),
            Dimension::Vector(9),
            Dimension::Matrix(2, 2),
            Dimension::Matrix(3, 4),
        ] {
            assert!(Manifold::SO3.try_get_so3_representation(dim).is_err());
            assert!(Manifold::SO3.try_get_tangent_dim(dim).is_err());
        }
    }
}
