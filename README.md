# chicago-permit-span

[![tests](https://github.com/philipp-gandolfi/chicago-permit-span/actions/workflows/tests.yml/badge.svg)](https://github.com/philipp-gandolfi/chicago-permit-span/actions/workflows/tests.yml)

**How long does a Chicago building permit take? chicago-permit-span measures decision time for every issued permit, by review type, and the stock of applications open on any day, counted from the permits later issued and labeled as the lower bound it is.**

Independent open-source project. Not affiliated with or endorsed by the City of Chicago or its Department of Buildings. Data: City of Chicago, Building Permits (data.cityofchicago.org, dataset ydr8-5enu). A sister project of [permit-clock](https://github.com/philipp-gandolfi/permit-clock), which covers San Francisco and Los Angeles; no code is shared.

Status: `alpha` · Apache 2.0 · Python 3.11–3.13 · standard library at runtime

## Try it in two minutes

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/philipp-gandolfi/chicago-permit-span?quickstart=1)

**No install:** open a codespace, wait until the terminal is ready (about two minutes), then run `chicago-permit-span demo`. A codespace runs on the free monthly hours of your own GitHub account.

With pip:

```sh
git clone https://github.com/philipp-gandolfi/chicago-permit-span
cd chicago-permit-span
python3 -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
chicago-permit-span demo
```

## What you will see

```text
SYNTHETIC data: invented permits in the city's column layout.
Review type                        Permits  Median     P90  Mismatch
STANDARD PLAN REVIEW                    23      67     176         3
EASY PERMIT WEB                         23       3       6         4
SIGN PERMIT                             14      27      38         1
Decision time: days from application start to issue. 61 records; 1 without both dates and 0 with issue before start were left out.
What this data cannot show:
- Only issued permits are published: applications still waiting, withdrawn or refused are missing, so the stock of open applications shown is a lower bound, and it is too low for recent days, whose open applications have mostly not been issued yet.
- The clock runs from application start to issue and includes time the applicant spends on corrections; it does not split the city's time from the applicant's.
- Speed is not quality: nothing here shows whether a review caught what it should have.
Open on 2026-04-30 and issued later (lower bound): 11
```

## The problem

A permit process should be judged on decision times together with quality, backlog and equal treatment of applicants. Published permit data usually supports only the first, and an average hides the slow tail. Before anyone compares months or review programs, the measure needs a label that says what it counts and what it leaves out.

## What it does

Two measures, defined so that anyone can recompute them from the city's Building Permits dataset (`ydr8-5enu`):

- **Decision time:** issue date minus application start date, in days, for each issued permit. Reported per review type as count, median and 90th percentile, because a median alone hides the long tail.
- **Open on day D (later issued):** permits whose application started on or before D and that were issued after D. This is the stock of applications in progress on that day, counted from the permits that were eventually issued. It is a **lower bound**: applications still pending, withdrawn or refused are not in the dataset, and for recent days most open applications have not been issued yet.

Commands:

- `chicago-permit-span fetch --since 2024-01-01` downloads five columns of issued permits (permit type, review type, application start date, issue date, processing time) page by page. No address, contractor or work description is requested.
- `chicago-permit-span report FILE --open-on 2025-06-30` prints decision time by review type and the open stock on that day; records without both dates or with issue before start are counted and left out, and the published `processing_time` is checked against the dates.
- `chicago-permit-span monthly FILE --first ... --last ... --out data/monthly.csv` writes decision time by issue month and review type, with the open stock at each month end.

## Results: permits issued from January 2024 to early December 2026

Data retrieved 6 December 2026 from the city's portal (five columns, no addresses or names); the monthly extract is [`data/monthly_2024-01_to_2026-11.csv`](data/monthly_2024-01_to_2026-11.csv). `chicago-permit-span report ... --open-on 2025-06-30` printed:

```text
Review type                        Permits  Median     P90  Mismatch
EXPRESS PERMIT PROGRAM               60979       2      22         0
STANDARD PLAN REVIEW                 11320      75     258         0
SELF CERT                             8768      31     119         0
SIGN PERMIT                           6800      36     161         0
CONVEYANCE DEVICE PERMIT              3278       0       7         0
DEMOLITION PERMIT                     1943       0      86         0
EASY PERMIT                           1229       0       0         0
DIRECT DEVELOPER SERVICES              839     105     309         0
TRADITIONAL DEVELOPER SERVICES          30       0      13         0
EASY PERMIT WEB                          2     140     167         0
Decision time: days from application start to issue. 95190 records; 2 without both dates and 0 with issue before start were left out.
What this data cannot show:
- Only issued permits are published: applications still waiting, withdrawn or refused are missing, so the stock of open applications shown is a lower bound, and it is too low for recent days, whose open applications have mostly not been issued yet.
- The clock runs from application start to issue and includes time the applicant spends on corrections; it does not split the city's time from the applicant's.
- Speed is not quality: nothing here shows whether a review caught what it should have.
Open on 2025-06-30 and issued later (lower bound): 2623
  STANDARD PLAN REVIEW                         1161
  SIGN PERMIT                                   450
  SELF CERT                                     438
  EXPRESS PERMIT PROGRAM                        419
  DIRECT DEVELOPER SERVICES                     143
  CONVEYANCE DEVICE PERMIT                        7
  DEMOLITION PERMIT                               4
  EASY PERMIT                                     1
```

`chicago-permit-span trend ... --review-type "STANDARD PLAN REVIEW"` printed:

```text
STANDARD PLAN REVIEW: decision time in days by issue month; open = lower bound
Month      Issued  Median     P90  Open at month end
2025-12       250      97     270               1100
2026-01       247     108     268               1060
2026-02       236      96     272               1088
2026-03       271     113     297               1108
2026-04       340      76     223               1066
2026-05       332      68     238                972
2026-06       295      89     275                930
2026-07       356      85     263                849
2026-08       337      92     245                692
2026-09       321      72     234                532
2026-10       321      99     287                293
2026-11       268     107     330                 32
```

The open stock falls in the last months because applications started then have mostly not been issued yet: it is a lower bound, as the definition says, and not a sign that the backlog has cleared.

## Run the checks

```sh
pip install -e ".[test]" ruff==0.16.9 mypy==2.4.1
ruff check . && ruff format --check .
mypy
pytest -q
```

## Status: alpha

The demo runs on synthetic records in the city's column layout. The open stock is a lower bound and is too low for the last months before a fetch. The clock includes time the applicant spends on corrections; the dataset does not split the city's time from the applicant's. The dataset was republished in October 2025; check the column names if a fetch fails.

## How this was built

Requirements, decision rules and acceptance criteria by Philipp Gandolfi. Implemented with AI coding assistants (Claude, ChatGPT); the model that builds a change never reviews it. Acceptance is based on the tests in this repository.

The review fields this project reports (problem, change, what to check, cost, comparison, review date) follow [progress-test](https://github.com/philipp-gandolfi/progress-test).

## Releases and security

Every release carries the wheel, the source archive, an SBOM and signed build provenance. Verify a download with `gh attestation verify <file> --repo philipp-gandolfi/chicago-permit-span`. Report a security problem privately, see [SECURITY.md](SECURITY.md).

## License

Apache 2.0, see [LICENSE](LICENSE).
