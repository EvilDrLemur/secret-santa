# cli-distribution Specification

## Purpose
Organizers can run the Secret Santa CLI from an installed wheel or from a source checkout and keep their exchange data in their chosen working directory.

## Requirements

### Requirement: Run the installed CLI from any working directory

Installing the project wheel with its declared dependencies SHALL make `python -m secret_santa` available outside the checkout.

#### Scenario: Display help from a clean installation

- **GIVEN** the wheel and its dependencies are installed in a clean Python environment
- **WHEN** the organizer runs `python -m secret_santa --help` outside the checkout
- **THEN** the command exits successfully and lists the draw, roster, sender, send, and offline review options
- **AND** it requires no roster and creates no draw

#### Scenario: Build with private exchange data in the package directory

- **GIVEN** the package directory contains a local roster and saved draw data
- **WHEN** the organizer builds a wheel
- **THEN** the wheel contains only the runtime Python modules and distribution metadata

### Requirement: Share the CLI and exchange data between launchers

The root `secret_santa.py` launcher and the installed module SHALL support the same options and exit behavior. Both SHALL resolve relative roster paths and named draw state from the working directory.

#### Scenario: Reopen a source-created draw using the installed module

- **GIVEN** the organizer used the root launcher to preview a named draw using a local roster
- **WHEN** the organizer removes the roster and previews that name in the same directory with the installed module
- **THEN** the preview shows the original assignment numbers, pairs, contacts, and statuses

#### Scenario: Invalid CLI usage at either entry point

- **WHEN** the organizer requests a preview without supplying a sender
- **THEN** both launchers report the missing sender and return the same unsuccessful exit code
