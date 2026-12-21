"""Find and read the process-wide Marionette configuration."""

import configparser
import os
import sys

conf_ = None


class ConfigError(ValueError):
    """A configuration file is missing, unreadable or invalid."""


def find_conf_file():
    for directory in ('.', sys.prefix, '/etc', os.path.dirname(__file__)):
        for subdir in ('', 'marionette'):
            path = os.path.join(directory, subdir, 'marionette.conf')
            if os.path.isfile(path):
                return path
    return None


def parse_conf(path=None):
    global conf_

    if path is None:
        path = find_conf_file()
    if path is None:
        raise ConfigError("Can't find marionette.conf")

    parser = configparser.ConfigParser()
    try:
        with open(path, encoding='utf-8') as source:
            parser.read_file(source)
    except (OSError, UnicodeError, configparser.Error) as error:
        raise ConfigError(f"{path}: {error}") from error

    settings = {}
    for key, read in (
        ('general.debug', parser.getboolean),
        ('general.autoupdate', parser.getboolean),
        ('general.update_server', parser.get),
        ('general.format', parser.get),
        ('client.client_ip', parser.get),
        ('client.client_port', parser.getint),
        ('server.server_ip', parser.get),
        ('server.proxy_ip', parser.get),
        ('server.proxy_port', parser.getint),
    ):
        section, option = key.split('.')
        try:
            settings[key] = read(section, option)
        except (configparser.Error, ValueError) as error:
            raise ConfigError(f"{path}: {key}: {error}") from error
    conf_ = settings


def _config():
    if conf_ is None:
        parse_conf()
    return conf_


def get(key):
    return _config()[key]


def set(key, value):
    _config()[key] = value
