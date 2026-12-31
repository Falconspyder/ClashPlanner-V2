import unittest,random,tempfile,time
from pathlib import Path
from engine import *
from service import Service

class TestEngine(unittest.TestCase):
    def test_deterministic(self):
        a=fresh(7);b=fresh(7)
        for _ in range(45):a=step(a);b=step(b)
        self.assertEqual(a,b)
    def test_diverge(self):self.assertNotEqual(step(fresh(7))["last_candidates"],step(fresh(8))["last_candidates"])
    def test_original_state_unchanged(self):
        a=fresh();b=step(a)
        self.assertEqual(a["episode"],0);self.assertEqual(b["episode"],1)
    def test_resources_and_crew_invariants(self):
        a=fresh()
        for _ in range(400):
            a=step(a);s=a["settings"]
            self.assertTrue(0<=a["ore"]<=s["storage_cap"])
            self.assertTrue(0<=a["energy"]<=s["storage_cap"])
            self.assertLessEqual(crew_busy(a),5)
            self.assertLessEqual(a["barriers"],s["max_barriers"])
            self.assertEqual(len(a["crews"]),6)
        self.assertGreater(a["crew_completions"],0);self.assertGreater(a["barriers"],0)
    def test_learning_updates(self):
        a=fresh()
        for _ in range(80):a=step(a)
        self.assertEqual(sum(r["n"] for r in a["models"].values()),80)
        self.assertTrue(any(abs(r["mean"])>1e-6 for r in a["models"].values()))
    def test_frozen_model(self):
        a=fresh(settings={"learning":False})
        for _ in range(10):a=step(a)
        self.assertEqual(a["models"],{})
    def test_zero_crew_target(self):
        a=fresh(settings={"crew_target":0})
        for _ in range(10):a=step(a)
        self.assertEqual(crew_busy(a),0)
    def test_zero_barrier_target(self):
        a=fresh(settings={"max_barriers":0})
        for _ in range(40):a=step(a)
        self.assertEqual(a["barriers"],0)
    def test_history_cap(self):
        a=fresh()
        for _ in range(275):a=step(a)
        self.assertEqual(len(a["history"]),250)
    def test_invalid_crew_target(self):
        with self.assertRaises(ValueError):fresh(settings={"crew_target":6})
    def test_invalid_resource_weights(self):
        with self.assertRaises(ValueError):fresh(settings={"ore_weight":0,"energy_weight":0})
    def test_invalid_seed(self):
        for v in ["abc",True,-1,2**31]:
            with self.assertRaises(ValueError):fresh(v)
    def test_invalid_integer_and_nan(self):
        for p in [{"barrier_cost":3.5},{"ore_weight":float("nan")},{"exploration":True}]:
            with self.assertRaises(ValueError):fresh(settings=p)
    def test_invalid_reserve(self):
        with self.assertRaises(ValueError):fresh(settings={"storage_cap":1000000,"ore_reserve":2000000})
    def test_budget(self):
        p=manual_budget(13_000_000,10_000_000,2_000_000,1_000_000,2_000_000,6,4,5,100,True)
        self.assertEqual((p["walls"],p["assign"],p["gold_after"],p["elixir_after"]),(9,1,3_000_000,2_000_000))
    def test_budget_no_free_builder(self):
        p=manual_budget(10,10,0,0,2,6,6,5,100,True)
        self.assertEqual(p["walls"],0)
    def test_budget_elixir_not_eligible(self):
        p=manual_budget(10,10,0,0,2,6,5,5,100,False)
        self.assertEqual(p["walls"],5)
    def test_budget_invalid(self):
        with self.assertRaises(ValueError):manual_budget(1,1,0,0,0,6,5,5,100,True)

class TestService(unittest.TestCase):
    def test_db_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"state.db";svc=Service(path,worker=False)
            svc.advance(12);snap=svc.snapshot()["data"];svc.close()
            svc=Service(path,worker=False)
            self.assertEqual(svc.snapshot()["data"],snap);self.assertEqual(len(svc.outcomes()),12)
            svc.close()
    def test_reset(self):
        with tempfile.TemporaryDirectory() as folder:
            svc=Service(Path(folder)/"state.db",worker=False);svc.advance(5);svc.reset(10)
            self.assertEqual(svc.state["seed"],10);self.assertEqual(svc.state["episode"],0);self.assertEqual(svc.outcomes(),[]);svc.close()
    def test_autonomous_run(self):
        with tempfile.TemporaryDirectory() as folder:
            svc=Service(Path(folder)/"state.db");svc.run(8,20)
            deadline=time.monotonic()+5
            while svc.snapshot()["running"] and time.monotonic()<deadline:time.sleep(.03)
            self.assertEqual(svc.state["episode"],8);self.assertFalse(svc.running);svc.close()
    def test_pause(self):
        with tempfile.TemporaryDirectory() as folder:
            svc=Service(Path(folder)/"state.db");svc.run(100,20);time.sleep(.15)
            svc.pause();n=svc.state["episode"];time.sleep(.15);self.assertEqual(svc.state["episode"],n);svc.close()
    def test_invalid_values(self):
        with tempfile.TemporaryDirectory() as folder:
            svc=Service(Path(folder)/"state.db",worker=False)
            with self.assertRaises(ValueError):svc.advance(0)
            with self.assertRaises(ValueError):svc.run(100,3)
            svc.close()
    def test_settings_while_running(self):
        with tempfile.TemporaryDirectory() as folder:
            svc=Service(Path(folder)/"state.db",worker=False);svc.run(30,2)
            with self.assertRaises(ValueError):svc.configure({"crew_target":5})
            svc.pause();svc.configure({"crew_target":4})
            self.assertEqual(svc.state["settings"]["crew_target"],4);svc.close()

if __name__=="__main__":unittest.main(verbosity=2)
