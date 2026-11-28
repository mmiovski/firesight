"""Check that the installed FireSight package is importable."""

import firesight
import firesight.data
import firesight.evaluation
import firesight.models


def test_package_imports():
    assert firesight.__name__ == "firesight"
