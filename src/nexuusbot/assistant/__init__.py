"""Research panel and assistant: one thin loop over the corporate endpoint."""

# The prefix every stored turn carries when the model did not answer. The
# cause follows it for the record; both surfaces hide the whole turn, so
# an internal word never reaches the screen. The second spelling is what
# desks stored before this build, kept hidden so an old turn stays off
# the screen too.
UNANSWERED_MARKER = "[not answered]"
LEGACY_UNANSWERED_MARKER = "[degraded]"
