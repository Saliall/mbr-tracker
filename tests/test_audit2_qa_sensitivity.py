"""Register the independent QA witnesses with the normal product suite."""
from audit2.qa.test_sensitivity import (
    test_missing_old_guard_recovered_only_from_diagnostics,
    test_unrepresentably_large_rank_never_overflows_import,
    test_whole_tournament_copy_merges_evidence,
    test_complementary_sources_cannot_wash_out_conflicts,
    test_closed_session_with_unknown_money_not_zero_or_hourly,
    test_folded_blocker_is_not_a_condition_of_the_declared_marginal,
    test_indented_rank_floor_valid_zero_and_bounty,
    test_summary_rank_floor_quarantines_even_old_value_on_reimport,
    test_tied_pages_exact_order_and_membership,
)

__all__ = [
    "test_missing_old_guard_recovered_only_from_diagnostics",
    "test_unrepresentably_large_rank_never_overflows_import",
    "test_whole_tournament_copy_merges_evidence",
    "test_complementary_sources_cannot_wash_out_conflicts",
    "test_closed_session_with_unknown_money_not_zero_or_hourly",
    "test_folded_blocker_is_not_a_condition_of_the_declared_marginal",
    "test_indented_rank_floor_valid_zero_and_bounty",
    "test_summary_rank_floor_quarantines_even_old_value_on_reimport",
    "test_tied_pages_exact_order_and_membership",
]
