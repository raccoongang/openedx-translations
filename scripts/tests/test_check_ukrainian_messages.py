"""
Tests for the check_ukrainian_messages.py script.
"""

import json

from ..check_ukrainian_messages import arguments, main, problems


def test_arguments_read_plural_branches_as_messages():
    assert arguments('{count, plural, one {{name} has # file} other {# files}}') == ['count', 'name']
    assert arguments('{kind, select, dropdown {Dropdown} null {}}') == ['kind']
    assert arguments('Opens in a new tab') == []


def test_a_sound_translation_passes():
    english = {'greeting': 'Hello, <b>{name}</b>', 'files': '{count, plural, one {# file} other {# files}}'}
    ukrainian = {
        'greeting': 'Вітаємо, <b>{name}</b>',
        'files': '{count, plural, one {# файл} few {# файли} other {# файлів}}',
    }

    assert problems(english, ukrainian) == []


def test_a_missing_a_blank_and_a_broken_translation_are_caught():
    english = {
        'a.missing': 'Save', 'b.blank': 'Cancel', 'c.broken': 'Hello, {name}', 'd.untagged': 'Read <link>it</link>',
    }
    ukrainian = {'b.blank': ' ', 'c.broken': 'Вітаємо, {user}', 'd.untagged': 'Прочитайте'}

    assert problems(english, ukrainian) == [
        'a.missing: not translated',
        'b.blank: blank',
        "c.broken: arguments ['user'] instead of ['name']",
        "d.untagged: tags [] instead of ['link']",
    ]


def test_the_script_fails_on_a_broken_catalogue_and_reads_every_source_shape(tmp_path, capsys):
    source = tmp_path / 'source.json'
    source.write_text(json.dumps({
        'plain': 'Save',
        'transifex': {'string': 'Max {size}'},
        'formatjs': {'defaultMessage': 'Hello, {name}', 'description': 'greeting'},
    }))
    good = tmp_path / 'good.json'
    good.write_text(json.dumps({
        'plain': 'Зберегти', 'transifex': 'Не більше {size}', 'formatjs': 'Вітаємо, {name}',
    }))
    broken = tmp_path / 'broken.json'
    broken.write_text(json.dumps({'plain': 'Зберегти', 'transifex': 'Не більше'}))

    assert main(['--check', str(source), str(good)]) == 0
    assert main(['--check', str(source), str(broken)]) == 1
    assert 'formatjs: not translated' in capsys.readouterr().err
