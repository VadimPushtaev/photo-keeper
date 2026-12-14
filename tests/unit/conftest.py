import pytest

from photo_keeper.config.step_config import StepConfig
from photo_keeper.layout import Layout


@pytest.fixture
def copy_step(tmp_path):
    return StepConfig(
        kind="copy",
        source="cloud:inbox",
        destination=Layout(tmp_path / "{year}/raw"),
        date_source="modified",
    )
