# Backend tests

The rules, layers, layout and what to do with a failing test are in
[`../../freetheplatform/_docs/testing-standard-backend.md`](../../freetheplatform/_docs/testing-standard-backend.md).
Scraper tests are in [`scraper_testing.md`](scraper_testing.md). Only what is
SplitCart's own is here.

## Run

```bash
venv/bin/python -m pytest          # or a folder or file; venv/Scripts/python on Windows
DJANGO_SETTINGS_MODULE=settings_test venv/bin/python manage.py makemigrations --check --dry-run
```

Use Python 3.12, the version the lockfiles are resolved for. On 3.14
`mysqlclient`, the machine-learning packages and the pinned `numpy`, `pandas` and
`matplotlib` have no wheels. The suite runs without any of them, except as below.

Failures that are the machine's, not the code's:

| Failure                                                                                     | Cause                                                                                                         |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| About 200, `No module named 'whitenoise'`                                                   | The virtualenv is older than `requirements.txt`: install from it                                              |
| 20 in `test_cart_optimization.py` and `test_calculate_optimized_cost.py`                    | On an Apple silicon Mac without Rosetta: the solver PuLP 3.2.1 ships for macOS is Intel-only (`Bad CPU type`) |
| `test_update_command.py`, `test_products_archive_reads_private_archive_and_preserves_files` | It asserts a Windows path, so it fails on macOS and Linux                                                     |
| 4 in `test_generate_command.py`, `No module named 'torch'`                                  | The machine-learning packages in `requirements_dev.txt` aren't installed; only `generate --subs` needs them   |

Any other failure is real.

## SQLite, not MySQL

`pytest.ini` names `settings_test`: `config.settings` with an in-memory SQLite
database and a fallback `SECRET_KEY`, so a clean clone can run the suite with no
`.env`, no MySQL grant and no `mysqlclient`. The site itself runs only on MySQL,
so a normal run doesn't test:

- collation and case on the unique `email` column, over-long values and index
  lengths (the serializers enforce the bounds);
- a migration SQLite accepts and MySQL rejects;
- **conditional unique constraints, which MySQL ignores.** `Cart`'s two "one active
  cart" constraints exist only in SQLite; on the live site only `Cart.save()` and
  the views keep to one.

To run on MySQL (needs `mysqlclient` and rights on `test_<DB_NAME>`), one run at a
time, because the runs would share a database:

```bash
SPLITCART_TEST_DB=mysql venv/bin/python -m pytest
```

There, `test_a_second_active_cart_cannot_be_forced_in` also fails, for the reason
above.

## Fixtures

- **Root `conftest.py`:** `api_client`, `drf_request_factory`, and `empty_caches`,
  which runs by itself: throttle counts live in a cache that the per-test rollback
  doesn't clear, so without it sign-in tests fail, and only in a full run.
- **`users/tests/conftest.py`:** `auth_client` signs in with session cookies, as the
  live site does. `anonymous_client` keeps one `anonymous_id`; a plain `api_client`
  is a different signed-out shopper on every request, which is how the tests prove
  two browsers can't see each other's carts.
- **`pipeline/tests/conftest.py`:** `mock_command`, for the service classes that take
  a management command to write progress to.
- **Absent on purpose:** the run lock and the missing-tables check the other sites
  have. Both guard a test database that outlives the run, and this one is in memory;
  the check also broke runs of files with no database tests. They would belong here
  if MySQL became the default.

A defect found while writing tests, and left for a decision, gets a test of the
right behaviour marked `xfail(strict=True)`: it fails the run the day the defect is
fixed. There are none today.
