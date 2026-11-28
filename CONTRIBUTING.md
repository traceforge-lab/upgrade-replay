# Contributing to UpgradeReplay

Thanks for your interest! Issues and pull requests are welcome in English or Portuguese.

## Ground rules

- **Never attach real or private data**, credentials, API keys or `.env` files. Reproduce problems with the fixtures in `examples/` or with a minimal synthetic file.
- Keep each pull request focused on one change, with tests.
- Do not add telemetry or new network access without discussing it in an issue first.

## Development setup

```sh
python -m pip install .
python -m unittest discover -s tests -v
```

## Making a change

1. Create a branch from `main`.
2. Add or update tests for the change.
3. Run the checks above and make sure they pass.
4. If the example output changes, rebuild the README figures with `python docs/make_charts.py`.
5. If you touched `.claude-plugin/` or `plugins/`, run `claude plugin validate .`.
6. Open a pull request and fill in the template.
