"""Synthetic tests of original functions, without executing the full grid search."""
import ast
from pathlib import Path
import unittest
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def load_functions(filename, names):
    tree = ast.parse((ROOT / 'src' / filename).read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    ns = {'pd': pd, 'np': np, 'TICK_SIZE': .25, 'POINT_VALUE': 50.0}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), filename, 'exec'), ns)
    return ns


class ResearchTests(unittest.TestCase):
    def test_conservative_same_bar_execution(self):
        f = load_functions('scan_BATCH_D_flow_proxy.py', {'resolve_trade'})
        bars = pd.DataFrame({'datetime': pd.date_range('2026-01-01 10:00', periods=2, freq='5min'),
                             'close': [100., 100.], 'high': [101., 110.],
                             'low': [99., 90.], 'atr': [2., 2.]})
        result = f['resolve_trade'](bars, 0, 'long', 1., .25, 1)
        self.assertEqual(result['exit_reason'], 'sl_same_bar')
        self.assertEqual(result['R'], -1.)

    def test_cost_conversion(self):
        f = load_functions('stress_BATCH_D_best.py', {'apply_costs'})
        trades = pd.DataFrame({'R': [1.], 'entry': [100.], 'stop': [98.]})
        self.assertAlmostEqual(f['apply_costs'](trades, 1, 5.).iloc[0], .7)

    def test_summary(self):
        f = load_functions('scan_BATCH_D_flow_proxy.py', {'max_dd', 'summarize'})
        trades = pd.DataFrame({'R': [1., -0.5, 1.], 'datetime': pd.date_range('2026-01-01', periods=3)})
        stats = f['summarize'](trades)
        self.assertAlmostEqual(stats['PF'], 4.)
        self.assertAlmostEqual(stats['maxDD'], -.5)
        self.assertAlmostEqual(stats['total_R'], 1.5)


if __name__ == '__main__':
    unittest.main()
