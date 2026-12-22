import pytest

from app.core.geo import Point, best_route, detour_ratios, haversine_km, route_length_km

ORIGIN = Point(0.0, 0.0)


def east(km: float) -> Point:
    return Point(0.0, km / 111.195)  # one degree of longitude on the equator is about 111.195 km


def test_distance_to_itself_is_zero():
    assert haversine_km(ORIGIN, ORIGIN) == 0


def test_one_degree_on_the_equator_is_about_111_km():
    assert haversine_km(ORIGIN, Point(0, 1)) == pytest.approx(111.195, abs=0.01)


def test_distance_is_symmetric():
    a, b = Point(18.58, 73.92), Point(18.52, 73.86)
    assert haversine_km(a, b) == pytest.approx(haversine_km(b, a))


def test_known_city_distance():
    paris, london = Point(48.8566, 2.3522), Point(51.5074, -0.1278)
    assert haversine_km(paris, london) == pytest.approx(343.5, abs=2)


def test_route_length_adds_up_the_legs():
    assert route_length_km(ORIGIN, [east(10), east(30)]) == pytest.approx(30, abs=0.01)


def test_best_route_visits_the_near_stop_first_on_a_straight_road():
    order, km = best_route(ORIGIN, [east(30), east(12)])
    assert order == (1, 0)
    assert km == pytest.approx(30, abs=0.01)


def test_best_route_with_no_stops():
    assert best_route(ORIGIN, []) == ((), 0.0)


def test_too_many_stops_are_refused():
    with pytest.raises(ValueError):
        best_route(ORIGIN, [east(i + 1) for i in range(8)])


def test_no_detour_on_a_straight_road():
    assert detour_ratios(ORIGIN, [east(30), east(12)]) == pytest.approx([1.0, 1.0], abs=1e-6)


def test_detour_ratio_grows_when_a_stop_is_off_the_route():
    north = Point(20 / 111.195, 0.0)  # 20 km north of the airport
    ratios = detour_ratios(ORIGIN, [east(30), north])
    assert max(ratios) > 1.5
