from dataclasses import dataclass

from photo_keeper.layout import Layout


@dataclass(frozen=True)
class TaggedLayout(Layout):
    tag: str = "default"
