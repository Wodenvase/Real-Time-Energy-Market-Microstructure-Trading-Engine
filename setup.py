#!/usr/bin/env python3
"""Build C++ extension module for energy trading engine."""

from setuptools import setup, Extension
from setuptools.command.build_ext import build_ext
import sys
import setuptools
import pybind11
import os

class get_pybind_include:
    """Helper to get pybind11 include path."""
    def __str__(self):
        return pybind11.get_include()

ext_modules = [
    Extension(
        'energy_engine',
        [
            'src/bindings/python_bindings.cpp',
            'src/core/order_book.cpp',
            'src/core/auction_engine.cpp',
            'src/core/constraints.cpp',
        ],
        include_dirs=[
            get_pybind_include(),
            'include',
        ],
        language='c++',
        extra_compile_args=['-O3', '-ffast-math', '-std=c++17'],
    ),
]

setup(
    name='energy_engine',
    version='0.1.0',
    author='Energy Trading Team',
    description='Real-time energy market execution engine',
    ext_modules=ext_modules,
    install_requires=['pybind11>=2.11.0'],
    cmdclass={'build_ext': build_ext},
    zip_safe=False,
    python_requires='>=3.8',
)
