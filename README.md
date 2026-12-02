# secret-santa

Lets you do Secret Santa assignments by providing the program with `people` and
`households`.  Participants will be  emailed their randomly assigned giftee.
Participants cannot be assigned someone from their own household.

## Prerequisites

* [python3.10+](https://www.python.org/downloads/) with the standard library `sqlite3` module
* [poetry](https://python-poetry.org/)

### Ubuntu

```bash
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt update
sudo apt install python3.10
curl -sSL https://install.python-poetry.org | python3.10 -
```

-----

## Bootstrap Repository

```bash
git clone git@github.com:EvilDrLemur/secret-santa.git
cd secret-santa
poetry install
poetry shell
```

-----

## Usage

```bash
python3 secret_santa.py --help
```

To start a new exchange, define the households and populate the `EVERYONE` roster. At most half the participants can belong to any one household, because each member needs a different recipient outside it. [Households](santa_common/houses.py) · [People](santa_common/people.py)

Run the preview from the directory you will use for the exchange. Replace the example sender with your Gmail address.

```sh
python3 secret_santa.py --draw family-2026 --sender-email sender@example.invalid
```

The first preview or send saves the roster and assignments under `.secret-santa/` in the current directory. This Git-ignored directory contains private contact details and gift assignments. Keep it for the duration of the exchange. Later runs with the same draw name reuse the saved roster, even if you edit the Python files. Omitting `--draw` uses the name `default`. Choose a fresh name for a new exchange.

When ready to send, add `--send-emails` and enter the sender’s password when prompted. Each assignment goes to the giver and every address in that giver’s `cc` list shown in the preview.

```sh
python3 secret_santa.py --draw family-2026 --sender-email sender@example.invalid --send-emails
```

### Recovering an interrupted send

Rerun the same send command to deliver the remaining **pending** assignments. It skips **confirmed** entries and holds **uncertain** entries for review. An uncertain entry means the sender lacks a recorded SMTP confirmation and the email may already have arrived. A send exits with status 1 while any entries still need review, even when it has delivered all pending assignments.

Use the stable assignment ID in the preview table to resolve an uncertain delivery. Once you verify receipt for assignment 2, this command marks it confirmed.

```sh
python3 secret_santa.py --draw family-2026 --confirm 2
```

If you verify the email did not arrive, use `python3 secret_santa.py --draw family-2026 --retry 2` to queue it. Both review commands work offline. Queued messages go out on the next `--send-emails` run.

If SMTP accepts some recipients and refuses others, the send reports the refused addresses and holds the assignment for review. Requeuing sends to the entire original recipient list, including addresses that already accepted the message.

-----
-----

## Points of Improvement

* Only works with gmail (could add SMTP param)
* Have to handcraft JSON files with people + addresses. Yuck. (read from gDrive? gContacts?)
* I'd like to preview the emails without having to send them (write HTML file)
* Better to template email text/HTML instead of what I'm doing (jinja?)
* Hardcoded email subject
* Tests
* Rules for assigning are hardcoded. For example if only one house wants to play it won't work.
