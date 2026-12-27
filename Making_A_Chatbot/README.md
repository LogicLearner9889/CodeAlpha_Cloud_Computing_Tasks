# Task 4: Website Chatbot

![Animated flow from a visitor question to an instant reply](assets/flow.svg)

A retrieval-based chatbot that answers common questions and can be added to any website with one line.

## How it works

Training patterns in `intents.json` are turned into TF-IDF word and character features. Each question is matched by cosine similarity. Below the confidence limit, the bot admits it did not understand and offers common topics.

## Run

```bash
pip install -r requirements.txt
python app.py          # demo store at http://127.0.0.1:5000
python evaluate.py     # accuracy report
pytest
```

## Add to your website

Deploy with the Dockerfile on any container host, with HTTPS. Set `ALLOWED_ORIGINS=https://www.yourshop.com` (the exact site address, no trailing slash), then paste this before `</body>`:

```html
<script src="https://your-chatbot-address/static/widget.js"></script>
```

If your site has a Content Security Policy, allow the chatbot address for scripts and connections, and allow the widget's inline styles.

## Train for your business

Replace the sample answers and patterns in `intents.json`, add test questions to `test_queries.json`, run `python evaluate.py`, then restart the app.

## Improve accuracy and engagement

`chat_log.jsonl` stores unanswered questions and Helpful or Not helpful votes. Add patterns for common unanswered questions. Emails and long numbers are removed, but tell visitors that questions may be logged.

## Error handling

Empty or long messages get 400, more than 30 messages a minute from one address gets 429, server faults get a safe message, and the widget reports connection problems and times out after 8 seconds.

## Limitations

* Answers only trained topics and does not remember earlier messages.
* The test set is small and written for the sample data.
* The message limit is per server process. Behind a proxy, visitors may share one limit.
* Container logs are lost on restart unless `LOG_FILE` points to persistent storage.
