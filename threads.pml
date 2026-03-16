/*
 * threads.pml — Formal verification of the Pthread mutex pattern
 * used in monte_carlo.cpp.
 *
 * Models N simulation threads competing for a single mutex before
 * batch-writing their local result buffers.
 *
 * Verified properties:
 *   1. Mutual exclusion  — at most one thread in the critical section
 *   2. Deadlock freedom  — the system always makes progress (no cycles)
 *   3. Starvation freedom — every thread eventually acquires the lock
 *
 * Run:
 *   spin -a threads.pml
 *   gcc -o pan pan.c
 *   ./pan                    (safety: deadlock + assertion checks)
 *   ./pan -f                 (liveness: weak-fairness / starvation)
 */

#define N 4          /* number of simulation threads — matches monte_carlo.cpp */

bool  mutex_locked = false;   /* models std::mutex                  */
byte  in_cs        = 0;       /* threads currently in critical section */
byte  done         = 0;       /* threads that have finished          */

/*
 * SimulationThread
 * ----------------
 * Phase 1 (compute): runs without any lock — pure parallel work.
 * Phase 2 (merge)  : acquires mutex, writes buffer, releases mutex.
 */
active [N] proctype SimulationThread()
{
    /* ── Phase 1: parallel computation (no lock needed) ── */
    skip;   /* represents local GBM loop — no shared state touched */

    /* ── Phase 2: mutex-guarded buffer merge ── */
    atomic {
        !mutex_locked;          /* block until mutex is free  */
        mutex_locked = true;    /* acquire                    */
    }

    /* ── Critical section ── */
    in_cs++;
    assert(in_cs == 1);         /* MUTUAL EXCLUSION: only one thread here */
    /* ... batch file write happens here ... */
    in_cs--;

    mutex_locked = false;       /* release */

    done++;
}

/*
 * Liveness claim: all N threads eventually complete.
 * Checked with ./pan -f (weak fairness).
 */
ltl all_threads_finish {
    [] <> (done == N)
}
