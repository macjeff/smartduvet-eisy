"""Which node values send a phone or Alexa alert."""
TITLE = 'Smart DuVet'
QUIET = ()
# (nodedef, driver, label, bad values or 'count' or 'new' or 'change', words, good values)
RULES = [
    ('controller', 'ST', 'connection', {0}, {0: 'to the duvet lost', 1: 'restored'}, (1,)),
    ('duvet', 'ST', 'duvet', {0}, {0: 'is not responding', 1: 'is responding'}, (1,)),
]
