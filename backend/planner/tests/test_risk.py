from planner.services.risk import (
    classify_rain,
    classify_snow,
    classify_wind,
    evaluate_checkpoint_risk,
    load_adjusted_wind_risk,
)


class TestWindBoundaries:
    def test_just_below_25_is_low(self):
        assert classify_wind(24.999) == "Low"

    def test_25_is_moderate(self):
        assert classify_wind(25) == "Moderate"

    def test_34_is_moderate(self):
        assert classify_wind(34) == "Moderate"
        assert classify_wind(34.999) == "Moderate"

    def test_35_is_high(self):
        assert classify_wind(35) == "High"

    def test_44_is_high(self):
        assert classify_wind(44) == "High"
        assert classify_wind(44.999) == "High"

    def test_45_is_severe(self):
        assert classify_wind(45) == "Severe"

    def test_54_is_severe(self):
        assert classify_wind(54) == "Severe"
        assert classify_wind(54.999) == "Severe"

    def test_55_is_no_travel(self):
        assert classify_wind(55) == "No Travel"
        assert classify_wind(70) == "No Travel"


class TestRainBoundaries:
    def test_just_below_010_is_low(self):
        assert classify_rain(0.099) == "Low"

    def test_010_is_moderate(self):
        assert classify_rain(0.10) == "Moderate"

    def test_just_below_025_is_moderate(self):
        assert classify_rain(0.249) == "Moderate"

    def test_025_is_high(self):
        assert classify_rain(0.25) == "High"

    def test_just_below_050_is_high(self):
        assert classify_rain(0.499) == "High"

    def test_050_is_severe(self):
        assert classify_rain(0.50) == "Severe"

    def test_100_is_severe(self):
        assert classify_rain(1.00) == "Severe"

    def test_above_100_is_no_travel(self):
        assert classify_rain(1.001) == "No Travel"
        assert classify_rain(1.5) == "No Travel"


class TestSnowBoundaries:
    def test_just_below_half_is_low(self):
        assert classify_snow(0.499) == "Low"

    def test_half_is_moderate(self):
        assert classify_snow(0.5) == "Moderate"

    def test_just_below_one_is_moderate(self):
        assert classify_snow(0.999) == "Moderate"

    def test_one_is_high(self):
        assert classify_snow(1.0) == "High"

    def test_just_below_two_is_high(self):
        assert classify_snow(1.999) == "High"

    def test_two_is_severe(self):
        assert classify_snow(2.0) == "Severe"

    def test_three_is_severe(self):
        assert classify_snow(3.0) == "Severe"

    def test_above_three_is_no_travel(self):
        assert classify_snow(3.001) == "No Travel"


class TestLoadRules:
    def test_55_mph_is_no_travel_for_any_load(self):
        risk, triggers = load_adjusted_wind_risk(55, 1)
        assert risk == "No Travel"
        assert triggers
        risk, _ = load_adjusted_wind_risk(60, 15_000)
        assert risk == "No Travel"

    def test_45_to_54_with_30000_stays_severe(self):
        risk, triggers = load_adjusted_wind_risk(45, 30_000)
        assert risk == "Severe"
        assert triggers == []
        risk, _ = load_adjusted_wind_risk(54.999, 30_000)
        assert risk == "Severe"

    def test_45_to_54_with_30001_is_no_travel(self):
        risk, triggers = load_adjusted_wind_risk(45, 30_001)
        assert risk == "No Travel"
        assert any("30,000" in item for item in triggers)
        risk, _ = load_adjusted_wind_risk(54, 30_001)
        assert risk == "No Travel"

    def test_35_to_44_with_40000_stays_high(self):
        risk, triggers = load_adjusted_wind_risk(35, 40_000)
        assert risk == "High"
        assert triggers == []
        risk, _ = load_adjusted_wind_risk(44.999, 40_000)
        assert risk == "High"

    def test_35_to_44_with_40001_is_severe(self):
        risk, triggers = load_adjusted_wind_risk(35, 40_001)
        assert risk == "Severe"
        assert any("40,000" in item for item in triggers)
        risk, _ = load_adjusted_wind_risk(44, 40_001)
        assert risk == "Severe"

    def test_load_rules_do_not_apply_below_35(self):
        risk, triggers = load_adjusted_wind_risk(34.9, 80_000)
        assert risk == "Moderate"
        assert triggers == []


class TestOverallRisk:
    def test_overall_is_worst_of_all_components(self):
        result = evaluate_checkpoint_risk(20, 0.30, 0.0, 35_000)
        assert result["wind_risk"] == "Low"
        assert result["rain_risk"] == "High"
        assert result["overall_risk"] == "High"

    def test_load_rule_can_dominate_overall(self):
        result = evaluate_checkpoint_risk(46, 0.0, 0.0, 35_000)
        assert result["wind_risk"] == "Severe"
        assert result["load_wind_risk"] == "No Travel"
        assert result["overall_risk"] == "No Travel"
        assert result["load_rule_triggers"]
        assert result["load_rule_applied"] == "Load rule: 46 mph + 35k lb → No Travel"

    def test_heavy_load_escalates_high_wind_to_severe(self):
        result = evaluate_checkpoint_risk(40, 0.0, 0.0, 45_000)
        assert result["wind_risk"] == "High"
        assert result["load_wind_risk"] == "Severe"
        assert result["overall_risk"] == "Severe"
        assert result["load_rule_applied"] == "Load rule: 40 mph + 45k lb → Severe"

    def test_light_load_has_no_applied_rule_below_55(self):
        result = evaluate_checkpoint_risk(48, 0.0, 0.0, 15_000)
        assert result["load_rule_applied"] is None
        assert result["overall_risk"] == "Severe"
