# Tasks

## 1. Package the application

- [x] 1.1 Move the roster, models, matcher, draw storage, and email renderer into `secret_santa/`. Update test imports and verify the existing behavior tests and email snapshot.
- [x] 1.2 Extract SMTP delivery and connect the root and module launchers to one CLI parser. Verify preview, recovery, error codes, and both launchers through the package and subprocess tests.
- [x] 1.3 Select the package explicitly in Poetry and update the README and scoped guides. Verify that the documented entry points and referenced files exist.

## 2. Verify distribution

- [x] 2.1 Run the full pytest suite, repository hooks, and CLI help checks.
- [x] 2.2 Build a wheel and install it with its dependencies in a clean environment. Run `python -m secret_santa --help` outside the checkout, inspect the installed module location, and reopen a fictional draw originally saved by the root launcher.
