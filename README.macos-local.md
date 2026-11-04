# Mac offline example

Run `./run-macos-local.sh`, enter `calc 2+3*4`, `doc rag`, then `exit`. This standard-library example requires no provider token. `python3.12 -m unittest tests/test_deepseek_migration.py -v` also passes offline. The separate model, Slack, Redis, vector and framework examples require their documented providers/data/dependencies; those integrations have not been executed.
