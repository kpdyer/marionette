import os
import re
import shutil
import tarfile
import tempfile
import threading
from pathlib import Path, PurePosixPath

from twisted.internet import threads

import requests

import marionette.conf
import marionette.dsl


def _package_dir(name):
    # A manifest entry names one version directory, never a path or URL.
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", name) or name.endswith("."):
        raise ValueError("Invalid format package name")
    return Path(marionette.dsl.get_format_dir()) / name


def _unpack_formats(archive, directory):
    # Copy only regular files into a new private directory. Never restore
    # archive permissions, links or devices, even on older Python versions.
    for member in archive:
        path = PurePosixPath(member.name)
        if (path.is_absolute() or ".." in path.parts or "\\" in member.name
                or ":" in member.name or any(part.endswith((" ", ".")) for part in path.parts)):
            raise ValueError("Invalid format archive path")
        target = directory / path
        if member.isdir():
            target.mkdir(parents=True, exist_ok=True)
        elif member.isfile() and path.parts:
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.extractfile(member) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output)
        else:
            raise ValueError("Expected regular files and directories in format archive")


class Downloader(threading.Thread):

    def __init__(self, src_url, dst_path,
                 socks_ip=None, socks_port=None):
        super(Downloader, self).__init__()
        self.src_url_ = src_url
        self.dst_path_ = dst_path
        self.socks_ip_ = socks_ip
        self.socks_port_ = socks_port

    def run(self):
        proxies = None
        if self.socks_ip_ and self.socks_port_:
            proxy_url = f"socks4://{self.socks_ip_}:{self.socks_port_}"
            proxies = {"http": proxy_url, "https": proxy_url}

        response = requests.get(self.src_url_, proxies=proxies, timeout=30)
        response.raise_for_status()

        with open(self.dst_path_, 'wb') as fh:
            fh.write(response.content)

        return self.dst_path_

def download_wrapper(use_marionette, url, dst_path, format_package):
    socks_ip = None
    socks_port = None
    if use_marionette:
        socks_ip = marionette.conf.get("client.client_ip")
        socks_port = marionette.conf.get("client.client_port")

    downloader = Downloader(url, dst_path, socks_ip, socks_port)
    downloader.run()

    return (format_package, dst_path)

class FormatUpdater(object):

    def __init__(self, addr, use_marionette=True, callback=None):
        self.addr_ = addr
        self.use_marionette_ = use_marionette
        self.callback_ = callback

    def do_update(self):
        manifest_file_url = 'http://%s/manifest.txt' % (self.addr_)

        fh = tempfile.NamedTemporaryFile()
        d = threads.deferToThread(download_wrapper, self.use_marionette_,
                                  manifest_file_url, fh.name,
                                  None)
        d.addCallback(self.unpack_manifest)

    def unpack_manifest(self, result):
        (format_package, manifest_path) = result

        with open(manifest_path) as f:
            manifest_contents = f.read()

        format_packages = manifest_contents.strip().split('\n')
        while '' in format_packages: format_packages.remove('')

        for format_package in format_packages:
            if not self.package_exists(format_package):
                self.install_package(format_package)

    def package_exists(self, format_package):
        return _package_dir(format_package).is_dir()

    def install_package(self, format_package):
        _package_dir(format_package)
        package_file_url = 'http://%s/%s.tar.gz' % (self.addr_, format_package)

        fh = tempfile.NamedTemporaryFile()
        d = threads.deferToThread(download_wrapper, self.use_marionette_,
                                  package_file_url, fh.name,
                                  format_package)
        d.addCallback(self.extract_package)

    def extract_package(self, result):
        (format_package, package_path) = result

        package_dir = _package_dir(format_package)
        if os.path.lexists(package_dir):
            raise FileExistsError(package_dir)

        # Install only after every member has been accepted and copied.
        with tempfile.TemporaryDirectory(dir=package_dir.parent, prefix=".update-") as staging:
            payload = Path(staging) / "package"
            payload.mkdir()
            with tarfile.open(package_path, "r:gz") as archive:
                _unpack_formats(archive, payload)
            payload.rename(package_dir)

        if self.callback_:
            self.callback_()
