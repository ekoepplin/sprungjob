{# Generic test (#124): a column's fill rate dropped below its own IQR fence.

   The fence is built from the history **without** the current build: this test runs on that very
   table, so including today's row would put the drop into its own baseline. Past days decide; today's
   rate is judged against that fence.

   The fixed floors in _marts__models.yml catch a field BA dropped or renamed outright; this test
   catches a slower drift. A column with fewer than `min_days` past days has no verdict: a fence over
   a handful of days says nothing.

   Portable across both targets: the quantiles go through macros/quantile.sql, because DuckDB has
   quantile_cont while BigQuery has no quantile aggregate at all (its percentile_cont is a window
   function). Both spellings interpolate, so they compute the same number. Verified on the fixture
   (AC2) and dry-run on BigQuery (AC3). #}

{% test fill_rate_within_iqr(model, column_name, lookback_days=28, min_days=14, min_drop=0.05) %}

{# The end of the window is the newest build date of the table, not the wall clock: a fixture build
   judges its own day, and a second build on the same day still compares against the earlier days. #}
{% set window_end = "(select max(build_date) from " ~ model ~ ")" %}

with history as (
    select column_name, build_date, fill_rate
    from {{ model }}
),

-- The past days of this column the fence is built from.
past as (
    select fill_rate
    from history
    where column_name = '{{ column_name }}'
      and build_date < {{ window_end }}
      and build_date >= {{ date_sub_days(window_end, lookback_days) }}
),

fences as (
    select
        count(*)                          as n_days,
        {{ median('past', 'fill_rate') }}         as median_rate,
        {{ quantile_cont('past', 'fill_rate', 0.25) }} as q1,
        {{ quantile_cont('past', 'fill_rate', 0.75) }} as q3
    from past
),

-- The rate of the build being judged: the newest row of this column.
latest as (
    select fill_rate
    from history
    where column_name = '{{ column_name }}'
      and build_date = {{ window_end }}
)

select
    '{{ column_name }}' as column_name,
    latest.fill_rate    as latest_fill_rate,
    fences.median_rate,
    fences.q1,
    fences.q3,
    -- The fence, and why `greatest`:
    -- The IQR term alone (Q1 - 1.5*IQR) misses a drop once the history already holds low days, because
    -- Q1 then sits low and drags the fence down with it (a stock that fell to 0.60 on a third of the
    -- window gets Q1 = 0.60, so the fence lands at 0.03 and the drop passes). median - min_drop is the
    -- band the fence may not sit above; `greatest` keeps whichever of the two is higher, so a drop is
    -- caught no matter what Q1 did. min_drop is 5 points, wide enough that a flat series (0.98 with a
    -- fraction of a point of noise) does not warn on wobble.
    greatest(fences.q1 - 1.5 * (fences.q3 - fences.q1),
             fences.median_rate - {{ min_drop }}) as lower_fence,
    fences.n_days
from latest
cross join fences
where fences.n_days >= {{ min_days }}
  and latest.fill_rate < greatest(fences.q1 - 1.5 * (fences.q3 - fences.q1),
                                  fences.median_rate - {{ min_drop }})

{% endtest %}
