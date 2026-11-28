"""Malformed interchange input is rejected rather than turning into a server error."""

import pytest

from app import ossie


@pytest.mark.parametrize("text", [
    "? [a, b]\n: invalid mapping key\n",
    "{\"version\": 1, \"version\": 2}",
])
def test_unusable_mapping_keys_are_rejected(text):
    with pytest.raises(ossie.ImportRejected):
        ossie.parse(text)
