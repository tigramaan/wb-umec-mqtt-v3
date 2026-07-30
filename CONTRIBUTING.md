# Contributing / Участие в разработке

Contributions are welcome. Keep changes small, contract-driven, and covered by tests.

Вклад в проект приветствуется. Изменения должны быть небольшими, основанными на контрактах и покрытыми тестами.

## Development flow

1. Create a branch from `main`.
2. Describe externally observable behavior and security boundaries.
3. Add or update regression and contract tests.
4. Run:

   ```bash
   python -m pip install -e .
   python -m pytest -q
   ```

5. Do not commit credentials, controller backups, logs, certificates, private keys, `.deb` artifacts, or local environment files.
6. Open a pull request with a concise description and verification evidence.

## Code and documentation

- Python 3.9 compatibility is required.
- Russian and English user-facing documentation must remain equivalent.
- Public behavior changes require updated contracts and migration notes.
- Retries must be bounded and observable.
- Secrets must not be accepted in command-line arguments or written to logs.

## License

By contributing, you agree that your contribution is licensed under the [MIT License](LICENSE).
