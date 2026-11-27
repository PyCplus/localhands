from app.community_domain import badges
from app.recognition import MIN_VERIFIED_MINUTES, community_points, score_for_units


def test_cube_root_is_rounded_down_exactly():
    assert score_for_units(0) == 0
    assert score_for_units(8) == 200
    assert score_for_units(27) == 300
    assert score_for_units(1_000_000) == 10000
    assert community_points(0, 30, 1) == 310
    assert community_points(1, 60, 0) == 594


def test_the_same_verified_hour_earns_less_at_higher_totals():
    def gain(minutes):
        return community_points(0, minutes + 60, 2) - community_points(0, minutes, 1)

    assert [gain(minutes) for minutes in (1000, 10000, 100000, 1000000)] == [20, 5, 2, 1]


def test_verified_efforts_gain_a_whole_point_even_when_the_root_score_is_flat():
    minutes = 1_000_000
    assert score_for_units(minutes + MIN_VERIFIED_MINUTES) == score_for_units(minutes)
    assert community_points(0, minutes + MIN_VERIFIED_MINUTES, 501) == community_points(0, minutes, 500) + 1
    assert community_points(1, minutes + MIN_VERIFIED_MINUTES, 500) > community_points(0, minutes, 500)


def test_repeat_help_and_community_organizing_have_separate_milestones():
    def earned(helps, organizes):
        return {badge['id'] for badge in badges(0, 0, 0, helps, organizes) if badge['earned']}

    assert earned(2, 2) == {'first-help', 'idea-to-action'}
    assert earned(3, 2) - earned(2, 2) == {'neighbor-you-can-count-on'}
    assert earned(2, 3) - earned(2, 2) == {'community-builder'}
