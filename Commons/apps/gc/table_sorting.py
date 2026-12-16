"""Application column semantics for the shared result-table sorting verifier."""
import re

from Commons.table_sorting import SortRule, SortingOptions


# ---------------------------------------------------------------------------
# Numeric values, file sizes, and compound cells
# ---------------------------------------------------------------------------

def sorting_options(app, tab):
    rules = {'Size': SortRule(kind='size', missing=('', 'Not Reported'))}
    if tab == 'Participants':
        rules['Samples'] = SortRule(kind='number')
        return SortingOptions(rules=rules, identity_column='Participant ID', cell_values=participant_sort_value)
    return SortingOptions(rules=rules)


def participant_sort_value(column, _identity, displayed):
    if column != 'Samples':
        return displayed
    # The column displays sample IDs, but its sort key is the number of samples.
    # The snapshot preserves rendered line breaks as semicolons.
    samples = [sample.strip() for sample in re.split(r'[,;]', displayed)]
    return str(sum(sample not in ('', 'Not Reported') for sample in samples))
