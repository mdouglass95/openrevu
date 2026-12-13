import pytest

from openrevu.view_history import View, ViewHistory


def v(page, zoom=1.0, y=0):
    return View(page, zoom, (0, y))


def test_a_new_history_has_nowhere_to_go():
    h = ViewHistory()
    assert not h.can_back and not h.can_forward
    assert h.back(v(0)) is None and h.forward(v(0)) is None


def test_back_returns_to_where_the_jump_started_and_forward_redoes_it():
    h = ViewHistory()
    h.jump(v(0, y=40), v(5))
    assert h.can_back and not h.can_forward
    assert h.back(v(5, y=10)) == v(0, y=40)
    assert h.can_forward and not h.can_back
    assert h.forward(v(0, y=40)) == v(5, y=10)      # the view as the user left it, not as the jump landed


def test_jumping_after_going_back_drops_the_forward_views():
    h = ViewHistory()
    h.jump(v(0), v(5))
    h.back(v(5))
    h.jump(v(0), v(2))
    assert not h.can_forward
    assert h.back(v(2)) == v(0)


def test_a_chain_of_jumps_walks_back_one_step_at_a_time():
    h = ViewHistory()
    h.jump(v(0), v(3))
    h.jump(v(3), v(7))
    assert h.back(v(7)) == v(3)
    assert h.back(v(3)) == v(0)
    assert h.back(v(0)) is None
    assert h.forward(v(0)) == v(3)
    assert h.forward(v(3)) == v(7)


def test_a_jump_that_goes_nowhere_is_not_recorded():
    h = ViewHistory()
    h.jump(v(2, y=5), v(2, y=5))
    assert not h.can_back


def test_zoom_alone_does_not_make_two_views_the_same():
    assert v(1, 1.0) != v(1, 2.0)


def test_the_oldest_views_are_dropped_past_the_limit():
    h = ViewHistory(limit=3)
    for i in range(10):
        h.jump(v(i), v(i + 1))
    seen = []
    cur = v(10)
    while (cur := h.back(cur)) is not None:
        seen.append(cur.page)
    assert seen == [9, 8, 7]


def test_limit_must_allow_one_step():
    with pytest.raises(ValueError):
        ViewHistory(limit=0)
