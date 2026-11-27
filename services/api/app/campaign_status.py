"""Administrative closure never cancels or fabricates an existing commitment."""


def is_closed(state):
    history = state.get('outcome_reviews', {}).get('history', [])
    return bool(history and history[-1]['decision'] in {'met', 'abandoned'})
