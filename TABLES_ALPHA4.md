Hand ordering is applied in SQLite to the entire selected scope before
LIMIT/OFFSET, with allowlisted fields, NULLS LAST and a stable hand-ID tie.
Chips/BB changes both display and numeric sort. Cards, position, stack and
double-click replay use the original stored hand. Positions columns are
saved locally; the default position order is independent of performance.
Tournament ordering uses the already computed filtered archive before
slicing, instead of sorting the visible page. No assumptions were added
to determine a likely start or convert unknown outcomes to busts.
