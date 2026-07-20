//! Custom serde helpers — deserialize JSON strings/arrays into model enums.

use serde::de;
use serde::{Deserialize, Deserializer, Serialize, Serializer};

use super::kind::SignalKind;
use crate::model::{DType, Dimension, Manifold};

pub(crate) fn deserialize_dim<'de, D>(d: D) -> Result<Dimension, D::Error>
where
    D: Deserializer<'de>,
{
    let v: Vec<usize> = Vec::<usize>::deserialize(d)?;
    Dimension::try_from_vec(&v).map_err(de::Error::custom)
}

pub(crate) fn serialize_dim<S>(value: &Dimension, serializer: S) -> Result<S::Ok, S::Error>
where
    S: Serializer,
{
    value.to_vec().serialize(serializer)
}

pub(crate) fn serialize_dim_opt<S>(
    value: &Option<Dimension>,
    serializer: S,
) -> Result<S::Ok, S::Error>
where
    S: Serializer,
{
    value.map(|dim| dim.to_vec()).serialize(serializer)
}

pub(crate) fn serialize_dim_vec<S>(value: &[Dimension], serializer: S) -> Result<S::Ok, S::Error>
where
    S: Serializer,
{
    value
        .iter()
        .map(|dimension| dimension.to_vec())
        .collect::<Vec<_>>()
        .serialize(serializer)
}

pub(crate) fn deserialize_dim_opt<'de, D>(d: D) -> Result<Option<Dimension>, D::Error>
where
    D: Deserializer<'de>,
{
    #[derive(Deserialize)]
    struct Wrapper(#[serde(deserialize_with = "deserialize_dim")] Dimension);
    Option::<Wrapper>::deserialize(d).map(|w| w.map(|w| w.0))
}

#[allow(dead_code)]
pub(crate) fn deserialize_dim_vec<'de, D>(d: D) -> Result<Vec<Dimension>, D::Error>
where
    D: Deserializer<'de>,
{
    let shapes: Vec<Vec<usize>> = Vec::<Vec<usize>>::deserialize(d)?;
    shapes
        .into_iter()
        .map(|v| Dimension::try_from_vec(&v).map_err(de::Error::custom))
        .collect()
}

pub(crate) fn deserialize_dtype<'de, D>(d: D) -> Result<DType, D::Error>
where
    D: Deserializer<'de>,
{
    let s: String = String::deserialize(d)?;
    DType::try_from_str(&s).map_err(de::Error::custom)
}

pub(crate) fn serialize_dtype<S>(value: &DType, serializer: S) -> Result<S::Ok, S::Error>
where
    S: Serializer,
{
    value.to_string().serialize(serializer)
}

pub(crate) fn serialize_dtype_opt<S>(
    value: &Option<DType>,
    serializer: S,
) -> Result<S::Ok, S::Error>
where
    S: Serializer,
{
    value.map(|dtype| dtype.to_string()).serialize(serializer)
}

pub(crate) fn deserialize_dtype_opt<'de, D>(d: D) -> Result<Option<DType>, D::Error>
where
    D: Deserializer<'de>,
{
    #[derive(Deserialize)]
    struct Wrapper(#[serde(deserialize_with = "deserialize_dtype")] DType);
    Option::<Wrapper>::deserialize(d).map(|w| w.map(|w| w.0))
}

pub(crate) fn deserialize_manifold_opt<'de, D>(d: D) -> Result<Option<Manifold>, D::Error>
where
    D: Deserializer<'de>,
{
    let s: Option<String> = Option::<String>::deserialize(d)?;
    match s {
        Some(s) => Ok(Some(Manifold::try_from_str(&s).map_err(de::Error::custom)?)),
        None => Ok(None),
    }
}

pub(crate) fn serialize_manifold_opt<S>(
    value: &Option<Manifold>,
    serializer: S,
) -> Result<S::Ok, S::Error>
where
    S: Serializer,
{
    value
        .map(|manifold| manifold.to_string())
        .serialize(serializer)
}

pub(crate) fn deserialize_signal_kind_opt<'de, D>(d: D) -> Result<Option<SignalKind>, D::Error>
where
    D: Deserializer<'de>,
{
    Option::<SignalKind>::deserialize(d)
}
