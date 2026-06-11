# Professor Cold Email

This script sends personalized research inquiry emails to professors listed in
`Directory.csv`.

## CSV format

The CSV columns are:

- `first_name` (required)
- `last_name` (required)
- `university` (required)
- `email` (required)
- `department` (optional)
- `field` (optional)
- `interest` (optional)

When `interest` is present, the email adds a personalized sentence about that
specific part of the professor's research. Missing optional values are omitted
without leaving blank placeholders in the message.

The included rows use fake names, institutions, and reserved `.example` email
addresses. Replace them with real professor information before running the
script.
