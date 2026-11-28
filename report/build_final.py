#!/usr/bin/env python3
"""Build the final report (report/report_final.html -> report.pdf).
Text: the edited report. Numbers and tables: bench/*.csv (via build_report.py).
Usage: python3 report/build_final.py && node report/html2pdf.js report/report_final.html report.pdf"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_report as br  # loads the measurements and builds the tables

img, B, syn_dir = br.img, br.B, br.syn_dir
FIG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figures")
fig = lambda name: img(os.path.join(FIG, name))

html = f"""<!doctype html><html><head><meta charset="utf-8"><title>OS Homework 1 Report</title>
<style>
body {{ font-family: 'Liberation Serif', 'Times New Roman', serif; font-size: 10.2pt; line-height: 1.3; color: #111; background: #fff; }}
h1 {{ font-size: 15pt; margin: 0; text-align: center; }}
.sub {{ text-align: center; margin: 2px 0 6px; padding-bottom: 4px; border-bottom: 1.5px solid #000; }}
h2 {{ font-size: 12pt; margin: 9px 0 3px; }} h3 {{ font-size: 10.6pt; margin: 6px 0 2px; }}
p {{ margin: 2px 0 4px; text-align: justify; }} ul {{ margin: 1px 0 4px; padding-left: 18px; }} li {{ margin: 0; }}
code {{ font-family: 'DejaVu Sans Mono', monospace; font-size: 8.4pt; }}
table {{ border-collapse: collapse; margin: 3px auto 5px; font-size: 8.6pt; }}
th, td {{ border: 1px solid #555; padding: 1px 5px; text-align: right; }} th {{ background: #eee; }}
td:first-child, th:first-child {{ text-align: left; }} td.best {{ font-weight: bold; }}
.cap {{ font-size: 8.6pt; text-align: center; margin: 1px 0 4px; }}
.tcap {{ font-size: 8.8pt; margin: 4px 0 0; text-align: center; }}
.grid3 {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0 4px; }}
.grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0 10px; align-items: start; }}
.avoid {{ break-inside: avoid; }} .q {{ font-weight: bold; margin: 5px 0 1px; }}
.env td:first-child {{ font-weight: bold; white-space: nowrap; }} .env td {{ text-align: left; }}
</style></head><body>
<h1>Operating Systems – Homework I Report</h1>
<div class="sub"><b>Word Frequency Analysis with Multiprocess and Multithreaded MapReduce</b><br>
Name: Süleyman Fatih Sert &nbsp;|&nbsp; Student No: 22050111031</div>

<h2>1. Introduction and Test Computer</h2>
<p>In this homework I implemented the same MapReduce-style word counting program in three different ways:
<code>mapreduce_shm</code> (processes + POSIX shared memory), <code>mapreduce_pipe</code> (processes + pipes, message
passing) and <code>mapreduce_thread</code> (POSIX threads). The three programs use the same code for tokenizing, the hash
table, partitioning and printing the output. So the only difference between them is how the work is shared and how the
partial results are sent back to the master. All three programs give the same output. I checked the output against the
given expected results, and also against a separate Python reference program for all files of D1–D5.</p>
<p>The command <code>make test</code> runs 145 checks: the sample files, chunk sizes of 1–7 bytes (which cut almost every
word), random files and error cases. All 145 checks pass. The programs also run cleanly under AddressSanitizer, UBSan and
ThreadSanitizer. The tests were done on the following computer:</p>
<table class="env">
<tr><td>CPU</td><td>Intel Core i5-10300H @ 2.50 GHz (turbo up to 4.5 GHz), 4 physical cores, 2 threads per core (laptop, plugged in to AC power)</td></tr>
<tr><td>Logical processors / RAM</td><td>8 / 16 GB</td></tr>
<tr><td>Operating system</td><td>Windows 11 (build 26200) with WSL2 – Ubuntu 26.04.1 LTS, Linux kernel 6.6.87.2-microsoft-standard-WSL2</td></tr>
<tr><td>Compiler</td><td>gcc 15.2.0 with <code>-O2 -std=gnu11</code></td></tr>
</table>

<h2>2. Program Design</h2>
<h3>2.1 Common Steps</h3>
<p><b>Step 1 – Input and partitioning:</b> Every file is checked with <code>stat()</code>. If a file is bigger than the chunk
threshold (<code>-c</code> option, 8 MiB by default), it is divided into k = ⌈size / threshold⌉ byte ranges of almost equal
size. Every file becomes at least one task (file index, start, end), even if it is empty.</p>
<p><b>Step 2 – Map:</b> Each mapper reads its range using <code>pread()</code> with a 64 KiB buffer. ASCII letters are
converted to lowercase, and every other byte is treated as a separator. For example, <code>world123test</code> gives the two
words "world" and "test". Words are counted in a local hash table that uses open addressing (FNV-1a hash and linear
probing, the words are stored in an arena). To handle words that are cut at chunk borders I used this rule: <i>a word
belongs to the chunk where its first letter is.</i> If the byte just before <code>start</code> is a letter, the mapper skips
the first letters, because they are part of the previous chunk's word. If a word is not finished at <code>end</code>, the
mapper continues reading after <code>end</code> until the word ends. This way every word is counted exactly once.</p>
<p><b>Step 3 – Reduce:</b> The partial tables of the same file are merged by adding the counts of the same words. Tables
of different files are never mixed.</p>
<p><b>Step 4 – Output:</b> For each file, in command-line order, the top 5 words are found in one pass with insertion. They
are sorted by count from highest to lowest, and words with equal counts are sorted alphabetically. If a file has no
words, the program prints "No words found". In all three programs, at most N mappers can be active at the same time.
If there are more tasks than N, the extra tasks are run later through a worker pool.</p>

<h3>2.2 Implementation I: Shared Memory</h3>
<p>The master creates a control region using <code>shm_open</code>, <code>ftruncate</code> and <code>mmap(MAP_SHARED)</code>.
This region has one entry for each task, which stores the file, the byte range, the status and the result size. The
master calls <code>fork()</code> once for every task, but never keeps more than N workers alive at the same time. Each
worker counts the words in its range and then creates its own result segment (<code>/mr_res_&lt;pid&gt;_&lt;task&gt;</code>).
The size of this segment is exactly the size of its serialized table. The worker writes the table into the segment,
writes the size and <code>status = 1</code> into the control region, and then calls <code>_exit()</code>.</p>
<p><b>Synchronization:</b> the master reads a task entry only after <code>waitpid()</code> reports that this worker has
exited. So the write always happens before the read and no lock is needed. Also, every control entry and every segment
is written by only one process. Then the master opens and maps the segment, merges it, and frees it with
<code>munmap</code>, <code>close</code> and <code>shm_unlink</code>. Merging is done while the other workers are still
running. If an error happens, the remaining workers are killed and reaped and all segments are unlinked. The test suite
checks that no <code>/dev/shm/mr_*</code> objects are left behind.</p>

<h3>2.3 Implementation II: Message Passing (Pipes)</h3>
<p>The master creates a pool of W = min(N, tasks) workers with <code>fork()</code>. These workers stay alive during the
whole run, and each one has two pipes. The <b>task pipe</b> carries a fixed-size message (task id, file index, start, end,
path length) followed by the file path. The <b>result pipe</b> carries a header (task id, status, byte count) followed by
the serialized table. Each worker closes the pipe ends that it does not use, including the master-side ends of the pipes
of the workers created before it. This is needed so that EOF is delivered correctly. At the start the master sends one
task to each worker and then waits on the result pipes with <code>poll()</code>. When a result arrives, the master reads
all of it, merges it, and sends the next task to that worker. When there are no tasks left, the master closes the
worker's task pipe, the worker sees EOF and exits, and the master reaps it with <code>waitpid()</code>. Synchronization
comes only from the blocking behaviour of the pipes. <code>SIGPIPE</code> is ignored, so a dead worker is reported as an
error instead of killing the master.</p>

<h3>2.4 Implementation III: POSIX Threads</h3>
<p>The main thread creates T = min(N, tasks) threads with <code>pthread_create()</code>. The threads take task indices from
a shared counter that is protected by a mutex. This counter and an error flag are the only shared data that can change.
Each thread counts into its own private table for each file. So if the same thread processes several chunks of the same
file, they are combined locally, and no lock is needed in the main counting loop. After <code>pthread_join()</code> of all
threads, only the main thread does the reduce step and merges at most T tables per file. It uses the first table directly
without copying it. The program also calls <code>mallopt(M_TOP_PAD, 64 MiB)</code> so that malloc grows each thread's
heap in big steps. The reason for this is explained in Section 6.</p>

<h2>3. Experimental Setup</h2>
<p>I used the official D1–D5 datasets from AYBÜZEM: D1: 1 MB; D2: 100 MB; D3: 4 × 25 MB; D4: 1, 5, 20 and 100 MB;
D5: 1, 5, 10, 25, 50, 75, 100 and 2 MB. Here 1 MB = 10<sup>6</sup> bytes. The files repeat the same English paragraph,
so every file has only 26 different words.</p>
<p>Each program measures its own time with <code>clock_gettime(CLOCK_MONOTONIC)</code>. The timer starts just before
partitioning and parallel setup, and stops after the results are printed and all workers and IPC objects are cleaned up.
The output was sent to <code>/dev/null</code>. The programs ran inside WSL2, and the datasets were on WSL's own ext4 file
system. Every configuration (3 implementations × 5 datasets × N ∈ {{1, 2, 4, 8, 16}}) was run 5 times and the median is
reported. The files were warm in the page cache, and I did one warm-up run for each dataset and implementation. The
default chunk threshold was 8 MiB, which gives 1, 12, 12, 17 and 35 tasks for D1–D5.</p>
<p><b>Note about variation:</b> repeated runs of the same configuration usually differed by 5–30%, and a few runs were
clear outliers. For example, two of the five pipe runs on D5 with N = 1 took 727 ms and 961 ms instead of about 540 ms,
and this also makes the speedup of that curve bigger. The median reduces the effect of such outliers, but differences
smaller than about 10% should not be over-interpreted. All scripts are in the <code>bench/</code> folder
(<code>make bench</code>).</p>

<div class="avoid"><h2>4. Results</h2>
<p>Figures 1–5 show the speedup T(1)/T(N) for each dataset (the dotted line is linear speedup). Figure 6 shows the
execution time for different chunk thresholds (D2, N = 4).</p>
<div class="grid3">
<div>{fig("speedup_D1.png")}</div><div>{fig("speedup_D2.png")}</div><div>{fig("speedup_D3.png")}</div>
<div>{fig("speedup_D4.png")}</div><div>{fig("speedup_D5.png")}</div><div>{fig("chunk_sweep.png")}</div>
</div>
</div>
<div class="avoid"><p class="tcap"><b>Table 1.</b> Median execution time in ms (5 runs). The fastest value for each dataset is in bold.</p>
{br.median_table()}</div>

<h2>5. Additional Experiments (Official Data)</h2>
<div class="avoid"><p class="tcap"><b>Table 2.</b> Chunk threshold test on D2 (one 100 MB file), N = 4, median ms. With 128M the file is not split.</p>
{br.t_chunk}</div>
<div class="grid2 avoid">
<div><p class="tcap"><b>Table 3.</b> D1 split into 128 KiB chunks, median ms.</p>{br.t_d1}</div>
<div><p class="tcap"><b>Table 4.</b> Fixed overhead: 10 tiny files (sample inputs), median of 21 runs, ms.</p>{br.t_over}</div>
</div>
<div class="avoid"><p class="tcap"><b>Table 5.</b> D4 with one task per file (<code>-c 1G</code>), median ms, compared with the default 8 MiB chunks.</p>
{br.t_nos}</div>

<h2>6. Extra Experiment: Large Vocabulary</h2>
<p>The official files have only 26 different words, so the frequency tables are very small and almost no result data is
moved between workers. To see how the designs behave when the partial results are big, I also ran the same experiments
on synthetic text with the same file sizes but with a Zipf-distributed vocabulary of 60,000 words
(<code>bench/gen_data.py</code>, results in <code>bench/synthetic/</code>). This experiment was done during development on a
different machine (a 4-core Intel Xeon 2.1 GHz virtual machine with Ubuntu 24.04 and gcc 13.3), so its absolute times
cannot be compared with Table 1.</p>
<div class="grid2 avoid"><div>
<p class="tcap"><b>Table 6.</b> Synthetic D2 (60,000-word vocabulary), median ms.</p>{br.t_syn}
<p>With big tables, threads are clearly the fastest with one worker. This is because the process versions have to
serialize every partial table, and then the master has to parse and hash it again.</p>
</div><div>{fig("thread_malloc.png")}
<div class="cap">Synthetic D2, threads with and without the malloc heap-growth setting.</div></div></div>
<p>Without the <code>M_TOP_PAD</code> setting, 16 threads needed 414 ms instead of 214 ms, and the system time went up
from 0.06 s to 0.45 s (Figure 7). The reason is that glibc gives every thread its own malloc arena and grows it in small
<code>mprotect</code> steps. Each step takes the process-wide address-space lock in write mode, and this blocks the page
faults of all the other threads. Processes have separate address spaces, so they do not have this problem. With the
official data this setting makes no difference (55 vs. 54 ms at N = 16), because the tables stay small.</p>

<h2>7. Discussion</h2>
<p class="q">Q1. Which implementation performs best for small input files? Why?</p>
<p>The multithreaded version. On D1 it takes 2.1 ms, while shared memory takes 2.5 ms and pipes take 2.4 ms. When the
data is this small, most of the runtime is setup cost. Table 4 shows only this cost: processing 10 tiny files takes
0.40 ms with one thread, 1.12 ms with one pipe worker and 3.26 ms with shared memory. The shared memory version forks a
process and creates, maps and unlinks a segment for every task, which is about 0.3 ms more per task than a thread when
run serially. A thread does not need a page-table copy, serialization or system calls to send its results. With the
default threshold D1 is only one task, so more workers cannot help, and all curves in Figure 1 stay near 1. When D1 is
split into 128 KiB chunks (Table 3), the times at N = 4 go down to 1.47–2.15 ms, and the threaded version is still the
fastest. After that point the gains are only a fraction of a millisecond, because the remaining work is smaller than the
cost of starting more workers.</p>

<p class="q">Q2. Which implementation performs best for large input files? Why?</p>
<p>On the official data the three versions are close. At N = 4 the fastest version is threads on every large dataset:
D2 62.0 ms, D3 65.2 ms, D4 83.1 ms and D5 169.5 ms. The threaded version is also the fastest overall on every dataset
(Table 1), while shared memory and pipes are close to each other. Because each table has only 26 words, the IPC data is
only a few hundred bytes per task. Almost all of the time is spent in the scanning loop, which is the same in all
versions and processes about 556 MB/s per core. The remaining differences come from per-task costs: threads need only one
mutex operation per task; pipes need one message round trip per task, and the N workers are reused; shared memory needs
one <code>fork()</code>, one new segment and one <code>waitpid()</code> per task. With one worker, both process versions are
about 8–10% slower than threads (on D2: 197 ms for shared memory and 194 ms for pipes, vs. 180 ms for threads). When the
partial results are big (Section 6), threads win by a bigger margin, because the process versions must serialize, copy
and re-hash every table.</p>

<p class="q">Q3. How does increasing the number of workers affect execution time?</p>
<p>Going from 1 to 2 workers reduces the time by about 40–50%. From 2 to 4 workers (the number of physical cores) the
time still goes down, but less than linearly. The average speedup at N = 4 over D2–D5 is 2.69 for shared memory, 2.75
for pipes and 2.80 for threads. The most likely reasons are: this laptop CPU runs a single core at up to 4.5 GHz, but
lowers the clock when all cores are busy; all cores share one 8 MB L3 cache and the memory bus; and the system runs
inside the WSL2 virtual machine together with Windows. The clock frequency was not measured, so this explanation is an
inference. From 4 to 8 workers, Hyper-Threading adds about 17% more on average, and the speedups at N = 8 are typically
3.0–3.5 (2.7–3.8 over all large datasets). Two hardware threads share the execution units of one core, so they give much
less than a second real core would. Beyond 8 workers there is no more gain (see Q7).</p>

<p class="q">Q4. What are the overheads of process creation, thread creation, shared memory and message passing?</p>
<ul>
<li><b>Process creation:</b> <code>fork()</code> copies the page tables and descriptors, and every later write causes a
copy-on-write page fault. <code>waitpid()</code> and process teardown add more cost. With 64 KiB chunks (about 1,500 tasks),
the fork-per-task shared memory version needs 252 ms on D2, compared with 76 ms at 8 MiB.</li>
<li><b>Thread creation:</b> cheap, because only a stack and a kernel task are created. Ten threads cost well under a
millisecond (Table 4). The hidden cost of threads is that they share one address space: malloc and page-fault contention
appear when the threads allocate a lot of memory (Section 6).</li>
<li><b>Shared memory:</b> the data does not pass through the kernel. But each segment costs <code>shm_open</code>,
<code>ftruncate</code>, <code>mmap</code>, <code>munmap</code> and <code>shm_unlink</code>, plus first-touch page faults. The
tables also have to be serialized, because pointers have no meaning in another process.</li>
<li><b>Message passing:</b> every byte is copied twice (user → kernel → user) in pieces of at most 64 KiB, with extra
system calls and context switches. Pipes need no explicit synchronization, and long-lived workers spread the fork cost
over many tasks. With 64 KiB chunks pipes need 96 ms, compared with 252 ms for shared memory.</li>
</ul>

<p class="q">Q5. Does splitting a large file into smaller chunks always improve performance?</p>
<p>No. Table 2 and Figure 6 show this. Without splitting (128M), the 100 MB file is a single task, so only one core works
and every version takes about 179–193 ms. Medium chunks from 256 KiB to 16 MiB are 1.7–2.8 times faster. Very small
chunks are bad for the process versions: shared memory needs 252 ms at 64 KiB, because every chunk adds a fork or a
message, a new table and a merge. Threads stay at about 61–78 ms from 64 KiB to 16 MiB, since an extra chunk costs them
only one mutex operation. Large chunks of 32 MiB leave only 3 tasks for 4 workers. The best chunk size gives a few tasks
per worker while the per-task overhead stays small.</p>

<p class="q">Q6. How does an uneven distribution of file sizes affect workload balancing?</p>
<p>When each file is one task, the largest file decides the total time. In D4 the 100 MB file is 79% of all the data.
With one task per file (Table 5), 4 workers give a speedup of only 1.18–1.25, because three workers finish early and sit
idle. With 8 MiB chunks, D4 becomes 17 tasks of similar size served from a shared pool, and the speedup at N = 4 goes up
to 2.68–2.73. So the load is balanced by splitting large files and by dynamic scheduling, where the next free worker
takes the next task.</p>

<p class="q">Q7. Why might increasing the number of workers beyond the number of CPU cores fail to improve performance?</p>
<p>The task is CPU-bound. This CPU has 4 physical cores with 2 hardware threads each, so at most 8 mappers can run at
the same time, and two of them share one core. Extra workers only time-share the same hardware threads and add more
costs: context switches, more process or thread creation, more partial tables to merge, cache pressure, and for threads
more contention on the shared address space. The master also needs CPU time to merge the results, and it has to compete
with them. Table 1 confirms this. Compared with N = 8, N = 16 changes the time by at most about 10%. The only exception
is shared memory on D5, which gets slower (193.3 → 233.1 ms): it creates 35 short-lived processes, and with 16 of them
running at once they compete for 8 hardware threads.</p>

<p class="q">Q8. What are the advantages and disadvantages of processes compared with threads for this application?</p>
<div class="grid2"><div><b>Processes</b><ul>
<li>(+) Strong isolation: a crashing mapper cannot corrupt the master, and the failure is detected through its exit status.</li>
<li>(+) No accidental sharing, so no data races.</li>
<li>(+) No contention inside one address space.</li>
<li>(−) Expensive creation, explicit IPC with serialization and copying, and more resources to clean up (segments, descriptors, zombie processes).</li>
</ul></div><div><b>Threads</b><ul>
<li>(+) Cheapest creation and fastest result exchange, because the tables are merged in place.</li>
<li>(+) Lower memory use, and the best or near-best times in every experiment.</li>
<li>(−) A bug in one thread can bring down the whole program.</li>
<li>(−) All shared state must be synchronized correctly. Here this is kept to one mutex-protected counter.</li>
<li>(−) Contention in the shared address space (malloc arenas, page faults) can limit scaling unless it is handled.</li>
</ul></div></div>
<p>For this CPU-bound, read-only workload, threads are the most efficient choice. The process designs give up some speed
in exchange for isolation.</p>

<h2>8. Conclusion</h2>
<p>All three designs produce the same, verified results and never run more than N mappers at a time. On the official
datasets and this 4-core/8-thread laptop, they reach speedups of about 2.7 at N = 4 and typically 3.0–3.5 at N = 8. The
differences between them are small, because most of the work is scanning text and the partial results are tiny. Threads
were the fastest for every input size. Shared memory with fork-per-task has the highest per-task overhead, and pipes are
in between. These differences become bigger with very small chunks or large vocabularies. For large and unequal inputs,
splitting big files into moderate, word-safe chunks together with dynamic scheduling is essential. Using more workers
than hardware threads does not help.</p>
</body></html>
"""
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "report_final.html"), "w").write(html)
print("wrote report/report_final.html")
