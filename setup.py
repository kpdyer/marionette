#!/usr/bin/env python3
# coding: utf-8

from pathlib import Path

from setuptools import find_packages, setup

setup(
    name='marionette-tg',
    version='0.2.0',
    description='Marionette - The polymorphic, programmable proxy.',
    long_description=Path("PYPI_README.md").read_text(encoding="utf-8"),
    long_description_content_type="text/markdown",
    author='Kevin P. Dyer',
    author_email='kpdyer@gmail.com',
    url='https://github.com/marionette-tg/marionette',
    license='MIT',
    scripts=['bin/marionette_client', 'bin/marionette_server'],
    packages=find_packages(),
    package_data={'marionette': ['marionette.conf', 'formats/*.mar', 'formats/**/*.mar', 'formats/**/**/*.mar']},
    include_package_data=True,
    python_requires='>=3.10',
    install_requires=Path("requirements.txt").read_text(encoding="utf-8").splitlines(),
    classifiers=[
        'Development Status :: 3 - Alpha',
        'Intended Audience :: Developers',
        'License :: OSI Approved :: MIT License',
        'Operating System :: OS Independent',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.10',
        'Programming Language :: Python :: 3.11',
        'Programming Language :: Python :: 3.12',
        'Programming Language :: Python :: 3.13',
        'Programming Language :: Python :: 3.14',
        'Topic :: Internet :: Proxy Servers',
        'Topic :: Security',
    ],
)
