"""Tests de la logique du repli (sans modèle, sans API, sans réseau).  python test_repli.py"""
import time, unittest
import numpy as np
from backends import FailoverBackend


class Faux:
    def __init__(self, rep):
        self.rep, self.appels, self.ko, self.lent = rep, 0, False, 0.0

    def classify(self, x):
        self.appels += 1
        time.sleep(self.lent)
        return (None, None) if self.ko else self.rep


class TestRepli(unittest.TestCase):
    def setUp(self):
        self.cloud, self.local = Faux(("c", 0.9)), Faux(("l", 0.8))
        self.msgs = []
        self.b = FailoverBackend(self.cloud, self.local, max_echecs=3, retry_s=0.2, on_status=self.msgs.append)
        self.x = np.zeros(82)

    def etats(self):
        return [m["state"] for m in self.msgs]

    def test_nominal(self):
        self.assertEqual(self.b.classify(self.x), ("c", 0.9))
        self.assertEqual(self.etats(), [])

    def test_bascule_au_troisieme_echec(self):
        self.cloud.ko = True
        for i in range(3):
            self.assertEqual(self.b.classify(self.x), ("l", 0.8))     # aucune image perdue
            self.assertEqual(self.b.repli, i == 2)
        for _ in range(20):
            self.b.classify(self.x)
        self.assertEqual(self.cloud.appels, 3)                        # l'API n'est plus appelée
        self.assertEqual(self.etats(), ["repli_local"])               # un seul message

    def test_echecs_non_consecutifs(self):
        for ko in (True, True, False, True, True):
            self.cloud.ko = ko
            self.b.classify(self.x)
        self.assertFalse(self.b.repli)

    def test_essais_espaces_puis_retour(self):
        self.cloud.ko = True
        for _ in range(3):
            self.b.classify(self.x)
        time.sleep(0.25); self.b.classify(self.x); time.sleep(0.05); self.b.classify(self.x)
        self.assertEqual(self.cloud.appels, 4)                        # un seul essai par période
        self.assertTrue(self.b.repli)
        self.cloud.ko = False
        time.sleep(0.25); self.b.classify(self.x); time.sleep(0.05)
        self.assertEqual(self.b.classify(self.x), ("c", 0.9))
        self.assertEqual(self.etats(), ["repli_local", "cloud"])

    def test_essai_lent_ne_fige_pas(self):
        self.cloud.ko = True
        for _ in range(3):
            self.b.classify(self.x)
        self.cloud.lent = 1.0
        time.sleep(0.25)
        t = time.monotonic(); self.b.classify(self.x)
        self.assertLess(time.monotonic() - t, 0.1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
