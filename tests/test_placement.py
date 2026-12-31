import pytest

from xbox_transfer.placement import Display

LEFT = Display("left", (-3000, -116, -1080, 916), 1)
PORTRAIT = Display("portrait", (-1080, -603, 0, 1257), 1.25)


@pytest.mark.parametrize(
    "display,rect", [(LEFT, (-2951, 24, 1352, 809)), (PORTRAIT, (-1075, -554, 1040, 1178))]
)
def test_placement_roundtrip(display, rect):
    saved = display.remember(rect, True)
    assert display.restore(saved) == rect
    assert saved["maximized"] is True


def test_missing_monitor_recenters_without_old_coordinates():
    saved = LEFT.remember((-2900, -78, 1140, 806), False)
    assert PORTRAIT.restore(saved) == PORTRAIT.restore({})
    assert PORTRAIT.restore(saved)[2:] != LEFT.restore(saved)[2:]


def test_rescale_on_same_display_and_keep_title_visible():
    large = Display("large", (0, 0, 2560, 1550), 1)
    saved = large.remember((140, 100, 1450, 960), False)
    scaled = Display("large", (-2500, 190, 60, 1740), 1.5)
    assert scaled.restore(saved) == (-2290, 1740 - 1440, 2175, 1440)
    saved["bounds"] = [-450, -870, 4400, 4500]
    assert scaled.restore(saved) == (-2500, 190, 2560, 1550)


def test_small_work_area_clamps_minimum():
    small = Display("tiny", (5, 6, 695, 502), 1.75)
    assert small.minimum == (690, 496)
    assert small.restore(None) == (5, 6, 690, 496)


@pytest.mark.parametrize(
    "bad",
    [None, "bad", {}, [1], [2, "s", 4, 5], [5, 3, float("nan"), 2], [1, 0, -4, 400], [1, 0, 1, 10**300]],
)
def test_broken_preferences_do_not_leave_window_offscreen(bad):
    assert LEFT.restore({"screen": "left", "bounds": bad}) == LEFT.restore({})
