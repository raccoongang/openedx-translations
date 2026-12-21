"""
Fail when a message an RG frontend shows has no Ukrainian translation, or a broken one.

A source is a JSON object of `{id: "English"}`, `{id: {"string": "English"}}`
(Transifex) or `{id: {"defaultMessage": "English"}}` (the shape `formatjs extract`
writes). Each source is checked against one `uk.json`: every id must be translated,
not blank, and keep the source's ICU arguments and rich-text tags.
"""

import argparse
import json
import re
import sys

NAME = re.compile(r'\s*([A-Za-z_]\w*)\s*')
BRANCHING = ('plural', 'select', 'selectordinal')
TAG = re.compile(r'</?([A-Za-z]\w*)\s*/?>')


def english_messages(source):
    """The English text of every id in a source file's object."""
    return {
        message_id: (value.get('defaultMessage') or value.get('string') or '')
        if isinstance(value, dict) else value
        for message_id, value in source.items()
    }


def _close(message, start):
    """The index just past the brace that closes the one opened before `start`."""
    depth = 1
    index = start
    while depth:
        if index >= len(message):
            raise ValueError(f'unbalanced braces in {message!r}')
        depth += {'{': 1, '}': -1}.get(message[index], 0)
        index += 1
    return index


def _arguments(message, found):
    """Collect the argument names of `message`, reading plural and select branches as messages."""
    index = 0
    while (start := message.find('{', index)) != -1:
        end = _close(message, start + 1)
        body = message[start + 1:end - 1]
        name = NAME.match(body)
        if name is None:
            index = end
            continue
        found.add(name.group(1))
        parts = body.split(',', 2)
        if len(parts) == 3 and parts[1].strip() in BRANCHING:
            branches = parts[2]
            cursor = 0
            while (opened := branches.find('{', cursor)) != -1:
                closed = _close(branches, opened + 1)
                _arguments(branches[opened + 1:closed - 1], found)
                cursor = closed
        index = end
    return found


def arguments(message):
    """The names of the ICU arguments a message interpolates, plural and select branches included."""
    try:
        return sorted(_arguments(message, set()))
    except ValueError:
        return ['<unbalanced braces>']


def tags(message):
    """The names of the rich-text tags a message wraps text in."""
    return sorted(set(TAG.findall(message)))


def problems(english, ukrainian):
    """Every id that is missing, blank or loses an argument or a tag in Ukrainian."""
    found = []
    for message_id, text in sorted(english.items()):
        translated = ukrainian.get(message_id)
        if translated is None:
            found.append(f'{message_id}: not translated')
        elif not translated.strip():
            found.append(f'{message_id}: blank')
        elif arguments(translated) != arguments(text):
            found.append(f'{message_id}: arguments {arguments(translated)} instead of {arguments(text)}')
        elif tags(translated) != tags(text):
            found.append(f'{message_id}: tags {tags(translated)} instead of {tags(text)}')
    return found


def read_json(path):
    with open(path, encoding='utf-8') as file:
        return json.load(file)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--check', nargs=2, action='append', required=True, metavar=('SOURCE', 'UK_JSON'),
        help='a source of English messages and the uk.json that must translate it; repeatable',
    )
    args = parser.parse_args(argv)

    failed = False
    for source, ukrainian in args.check:
        found = problems(english_messages(read_json(source)), read_json(ukrainian))
        for line in found:
            print(f'{ukrainian}: {line}', file=sys.stderr)
        failed = failed or bool(found)
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
