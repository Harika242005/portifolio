# Harika’s portfolio

Start the site with Python 3.9 or newer.

```sh
python3 serve.py
```

Open http://127.0.0.1:49319/. The entry page asks visitors for their name and saves it before opening the portfolio. The database is created in `.visitor-data/visitors.sqlite3`.

To view the visitor log from the folder where the site was started:

```sh
python3 serve.py --list-visitors
```

## Render deployment

Deploy this repository as a Python web service. Use `python3 serve.py` as the start command and set:

- `VISITOR_LOG_URL` to `https://padala-harika-vani-portfolio.hr-2b2f37.chatgpt.site/start`.

The Render service hosts the portfolio and the name form. It writes each accepted visitor name to the existing portfolio’s durable D1 database through its HTTPS entry endpoint. The hosted database can be inspected by the site owner in Sites. Local development continues to use SQLite.
