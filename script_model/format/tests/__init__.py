# -*- coding: utf-8 -*-
import os


def load_tests(loader, tests, pattern):
    """python -m unittest script_model.format.tests 即可发现全部用例。"""
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    return loader.discover(os.path.dirname(os.path.abspath(__file__)),
                           top_level_dir=root)
