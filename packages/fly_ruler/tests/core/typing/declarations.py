"""Static contract checks for declaration callback signatures."""

from typing import assert_type

import fly_ruler_core as fr
from fly_ruler_core import BlockHandle, PyIrBuilder, SubsystemHandle
from pydantic import BaseModel


class Settings(BaseModel):
    gain: float


@fr.block
def gain_block(gain: float, *, enabled: bool = True) -> None:
    del gain, enabled


@fr.block(config=Settings)
def configured_block(settings: Settings, scale: float = 1.0) -> None:
    del settings, scale


@fr.system
def plant(scale: float, *, label: str) -> None:
    del scale, label


@fr.system(config=Settings)
def configured_system(settings: Settings) -> None:
    del settings


def check_declaration_types() -> None:
    assert_type(gain_block("gain", 2.0, enabled=False), BlockHandle)
    assert_type(configured_block.Config, type[Settings])
    assert_type(configured_system.Config, type[Settings])
    assert_type(plant("child", 1.0, label="inner"), SubsystemHandle)
    assert_type(plant.build("root", 1.0, label="aircraft"), PyIrBuilder)


def check_configured_declaration_base_members() -> None:
    # Configured declarations keep the inherited interface and callback signature.
    assert_type(configured_block.description, str)
    assert_type(configured_block.type_id, str)
    assert_type(configured_system.description, str)
    assert_type(configured_block("gain", Settings(gain=2.0), scale=3.0), BlockHandle)
    assert_type(
        configured_system("child", settings=Settings(gain=2.0)), SubsystemHandle
    )
    assert_type(configured_system.build("root", Settings(gain=2.0)), PyIrBuilder)
    configured_block.fn(Settings(gain=2.0), scale=3.0)
    configured_system.fn(settings=Settings(gain=2.0))
