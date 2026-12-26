---
module: client-data-privacy
letter: D
load: on-demand
trigger: confidential, personal data, customer data, secrets, share with client
budget: 80
---
- **D1** [M] Keep the client's internal information in the private repo; publish or send a piece only when the user confirms it.
- **D2** [M] Do not copy customers' or users' personal data into prompts, logs, tests or screenshots; use invented data.
- **D3** [M] Do not open env files, secrets folders or deploy config with passwords; deploy scripts that need them run in the user's own terminal.
- **D4** [M] Share results with the client only through the share script, in the client's language, with a dry run first.
- **D5** [M] Mask account, card and IBAN numbers to the last four digits.
- **D6** [M] Show customer names or logos on a site only with that customer's written consent, recorded in the customers doc.
- **D7** [M] Read and write only the Drive folders in `rules.py drives list`; ask before using another or when the list is empty.
