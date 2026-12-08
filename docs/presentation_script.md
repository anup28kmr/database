# Presentation Script: The IMDb Movie Database

Anup & Dabo · Databases (LTAT.02.021), University of Tartu · Fall 2026

**Length:** about 10 minutes, then questions. **Slides:** 9.
**Who speaks:** Anup owns the odd questions (Q1, Q3, Q5, Q7, Q9), the data loading and the indexes.
Dabo owns the even questions (Q2, Q4, Q6, Q8, Q10), the ER design, the transactions and the
constraint tests.

| # | Slide | Speaker | Time |
|---|---|---|---|
| 1 | Cover | Both | 0:30 |
| 2 | The IMDb Dataset | Anup | 1:00 |
| 3 | ER Diagram | Dabo | 1:30 |
| 4 | From ER Model to Tables | Dabo | 0:45 |
| 5 | Natural Language Queries | Both | 0:45 |
| 6 | SQL Examples | Dabo | 1:30 |
| 7 | Relational Algebra | Anup | 1:30 |
| 8 | Complications | Anup | 1:30 |
| 9 | Demo, Thanks and Questions | Dabo | 1:30 |

---

## Before you start

- [ ] Start the database and the app: `docker compose up -d` in the project folder. Wait about
      10 seconds, then check that http://localhost:8080 shows the IMDb Query Explorer.
- [ ] Open two browser tabs for the demo: `http://localhost:8080/#q2/run` and
      `http://localhost:8080/#q5/analyze`.
- [ ] Open the slides and have the report PDF ready in case someone asks about a detail.
- [ ] If the app does not start, the screenshot on the last slide is the backup. Do not debug live.

---

## Slide 1: Cover (Both, 0:30)

**Anup:** "Hello, we are Anup and Dabo. Our project is a PostgreSQL database built from the official
IMDb datasets: movies, TV series, episodes, ratings and the people who make them."

**Dabo:** "We split the ten questions alternately, so each of us presents five. We'll also each
present the parts we led. Anup starts with the data."

---

## Slide 2: The IMDb Dataset (Anup, 1:00)

**Anup:** "The data is IMDb's official non-commercial dataset: seven tab-separated files, refreshed
every day, with more than 200 million rows in total.

Loading all of it would make every experiment slow, so we kept a subset: every title with at least
1,000 votes, plus the series and episodes that belong to them. That is 1.35 million of the 13 million
titles, and 17 million of the 103 million cast and crew rows. All the thresholds in our questions,
like 100,000 votes or 50 movies, are far above 1,000, so the answers are the same as on the full data.

The raw files needed some cleaning. Genres and directors are stored as comma-separated lists, which
breaks first normal form, so we split them into many-to-many tables. IMDb writes NULL as backslash-N,
and some rows have impossible values, like an end year before the start year. Those become NULL so
that our CHECK constraints hold.

The load has three steps: a Python pre-filter, a bulk copy into all-text staging tables, and then one
transaction that types and cleans the data into the nine final tables. So either everything is loaded,
or nothing."

**Hand-over:** "Dabo will show how we modelled this data."

---

## Slide 3: ER Diagram (Dabo, 1:30)

**Dabo:** "This is our ER model. Rectangles are entities, diamonds are relationships and ovals are
attributes. Keys are underlined. A dashed underline is a partial key, and (O) marks an optional
attribute, one that can be NULL.

Title is the centre. Movies, series and episodes all have the same attributes, so they are one entity,
told apart by title_type.

Rating and Title_Aka are weak entities: they only exist for a title and are identified through it.
A rating has no key of its own; we keep it separate because many titles have no rating, and IMDb
updates ratings every day. An alternative title is identified by its title plus an ordering number.

Genres and directors were comma lists in the files. In the model they are proper many-to-many
relationships: classified_as and directs.

Some relationships have attributes of their own. works_on, which connects people to titles, carries
the category, like actor or director, the job and the characters played. These belong to the
relationship, not to the person or the title.

Finally, episode_of is recursive: an episode is a title, and its series is also a title. One series
has many episodes."

**Hand-over:** "On the next slide, the same model as tables."

---

## Slide 4: From ER Model to Tables (Dabo, 0:45)

**Dabo:** "Here is how the model becomes tables, using the standard mapping rules. Each entity becomes
a table, and its key becomes the primary key. A weak entity takes its owner's key: title_aka is keyed
by tconst plus ordering, and rating simply reuses tconst.

Each many-to-many relationship becomes its own table holding both keys: title_genre, title_director
and title_principal. The recursive episode_of becomes the episode table, which points to title twice:
once for the episode, once for its series.

We also checked the database against this schema automatically. Every join in all 47 of our queries
follows one of these key paths."

**Hand-over:** "Now the questions we asked of this database."

---

## Slide 5: Natural Language Queries (Both, 0:45)

**Dabo:** "We wrote ten questions and split them alternately, so we each have five with a similar mix
of techniques: joins, aggregation, set operations and window functions."

**Anup:** "Mine are the odd ones. For example, Q5: which directors have never directed a movie rated
below 7.0? And Q9: which movies are rated above the average of their own genre and decade?"

**Dabo:** "Mine are the even ones, like Q2: who directed the ten highest-rated movies with more than
half a million votes? And Q10: the top three movies of each year from 2000 to 2024. Let me show two of
them in SQL."

---

## Slide 6: SQL Examples (Dabo, 1:30)

**Dabo:** "On the left is Q4: actors who appeared in more than 50 movies, with the average rating of
those movies.

A CTE first collects the distinct actor–movie pairs. We need DISTINCT because the same person can
appear twice in one title's cast. Then we group by actor and keep only the groups with more than 50
movies. That condition must go in HAVING, not WHERE, because it is about the group, after counting.
The result is 246 actors, led by Nassar with 151 movies.

On the right is Q10: the top three movies of each year. This is a top-N-per-group problem.
ROW_NUMBER, partitioned by year and ordered by rating, ranks the movies inside each year, and we keep
ranks one to three. Many movies share the same rating, so we added the number of votes as a
tie-breaker. That makes the answer deterministic.

We also wrote Q10 a second way, with a LATERAL join. Both return the same 75 rows: 25 years times
three."

**Hand-over:** "Anup will show the relational algebra behind these queries."

---

## Slide 7: Relational Algebra (Anup, 1:30)

**Anup:** "We wrote the relational algebra for every query in the notation of Lecture 7.

At the top, B3 answers Q1 without a join. Two selections each give a set of title keys: the recent
movies, and the highly rated titles. The intersection keeps the keys in both. It returns the same four
movies as the join version of Q1.

Q5, 'never directed a movie below 7.0', is a universal condition. In relational algebra that is a
set difference: all directors of rated movies, minus the directors who have at least one movie below
7.0. In SQL we wrote it three ways: NOT EXISTS, EXCEPT, and GROUP BY with HAVING MIN of at least 7.0.
All three return the same 4,412 directors.

The plan on the right shows how PostgreSQL runs NOT EXISTS: as a Hash Anti Join. It builds a hash
table of the 'bad' directors and keeps only the rows with no match. That is exactly the set difference.

And Q4's HAVING from the previous slide is simply a selection applied on top of the grouping, gamma."

**Hand-over:** "Not everything went smoothly, though."

---

## Slide 8: Complications (Anup, 1:30)

**Anup:** "Our biggest complication was Q9: movies rated above the average of their genre and decade.

The literal translation is a correlated subquery: for every movie, compute the average of its genre
and decade. It took 11.3 seconds even for only 230 well-known movies, and over all movies it hit our
two-minute timeout. The plan explains why: the subquery becomes SubPlan 1, which runs once for every
outer row, 230 times.

We rewrote it twice. A CTE computes all the averages once and then joins them back, and a window
function, AVG OVER a partition, does the same in one pass. Both take 0.2 seconds and give the same
count.

Second, indexes. We added seven secondary B-tree indexes. They help selective lookups enormously: the
LATERAL version of Q10 went from 24 seconds to 6 milliseconds. But they don't help queries that read
whole tables anyway, and they cost space: one index alone is 137 megabytes.

Last, a loading problem. Our first full load was lost after 14 minutes when the container stopped,
because unlogged staging tables are emptied after a crash. The Python pre-filter fixed this and cut
the load to about three minutes."

**Hand-over:** "Dabo will now show the application."

---

## Slide 9: Demo, Thanks and Questions (Dabo, 1:30)

**Dabo:** "To test all our queries, we built a small Spring Boot application, the IMDb Query Explorer.
We created it with the help of AI."

*Live demo, if the app is running:*

1. Open the `#q2/run` tab: "On the left are all our questions. Here is Q2 with its answer: the ten
   highest-rated movies with their directors. I can change a threshold, for example the minimum
   votes, and run it again."
2. Open the `#q5/analyze` tab: "Here is Q5 with its measured query plan. You can see the Hash Anti
   Join we just talked about, with real times."

*If the app is not running:* point to the screenshot on the slide and describe the same two steps.

**Dabo:** "The app also has automated tests: every query must run and satisfy its question, and the
alternative versions must agree. Our 16 constraint tests with ad-hoc data all behave as expected, and
we demonstrated transactions with COMMIT, ROLLBACK, SAVEPOINT and SELECT FOR UPDATE.

Thank you. Do you have any questions?"

---

## Question bank

Answers are short on purpose: give the answer, then stop. The person in brackets answers by default.
If one of you gets stuck, the other takes over.

### ER model and design (Dabo)

**Why is Rating a separate table and not columns of Title?**
Many titles have no rating, so the columns would mostly be NULL. Ratings also change daily while title
data rarely changes, so a separate table can be refreshed on its own. It is a one-to-zero-or-one
relationship, and rating's primary key tconst is also its foreign key to title.

**Why is Rating a weak entity? It has no partial key.**
It has no key of its own: a rating is identified only by its title, and it cannot exist without one.
In a one-to-one identifying relationship the owner's key is the whole key, so no partial key is
needed. Title_Aka is the other weak entity, and it does have a partial key: ordering.

**Why are movies, series and episodes one table instead of a specialisation hierarchy?**
They share all attributes. Subclass tables would need joins for every query, and every question
filters on the type anyway. A CHECK on title_type allows only the eleven valid types.

**Why model episode_of as a relationship and not a subclass of Title?**
The episode data (series, season, episode number) describes how one title relates to another. It is a
recursive one-to-many relationship. Its table is keyed by the episode, has a second foreign key to the
series, and a CHECK forbids an episode being its own parent.

**What does (O) mean, and the crow's-foot symbols?**
(O) marks an optional attribute that may be NULL. The symbol at an entity says how many of that entity
one instance on the other side is related to: two bars exactly one, a bar and a circle zero or one, a
crow's foot and a circle zero or many.

**Why does works_on have attributes?**
Category, job and characters describe one person's role in one title. For example, "actor, playing
Forrest Gump" is neither a fact about Tom Hanks in general nor about the film in general.

**Why is the key of title_principal (tconst, ordering) and not (tconst, nconst)?**
The same person can appear twice on one title in different roles, for example as director and as
writer. IMDb numbers the principals of each title, so (tconst, ordering) is unique.

**Why a surrogate key for Genre?**
Genre names are short strings repeated in millions of rows. A smallint genre_id is smaller and faster
to join. The name is still UNIQUE, so it is a candidate key.

### Normalisation (Dabo, Anup supports)

**Which normal form is your schema in?**
BCNF. In every table, each attribute depends on the whole key, and the only determinants are candidate
keys. In genre, both genre_id and name are candidate keys, which BCNF allows.

**Where was the original data not normalised?**
Genres and directors were comma-separated lists in one field, which breaks first normal form. We split
them with string_to_array and unnest into the tables title_genre and title_director.

**Is there any redundancy left?**
Directors appear both in title_director (from IMDb's crew file) and as category 'director' in
title_principal, the principal cast and crew. They are two different IMDb sources: the crew file lists
all directors, while principals lists only the top-billed people. Q6 uses this on purpose: it compares
directors with actors on the same title.

### Constraints and data quality (Dabo)

**Which constraints did you use?**
Primary keys, foreign keys with ON DELETE CASCADE from Title to its dependent tables, NOT NULL, UNIQUE
on genre names, and CHECK constraints: rating between 1 and 10, votes not negative, end year not before
start year, death year not before birth year, positive runtime, an episode not its own parent, and
fixed lists of title types and roles.

**How did you test them?**
With 16 statements of ad-hoc data. Thirteen must be rejected, three valid ones accepted. Each runs in
its own sub-transaction that is always rolled back, so the database is not changed. All 16 behave as
expected.

**What did you do with dirty values?**
Values that would break a CHECK, like an end year before the start year or a runtime of 0, became NULL.
We kept the row rather than drop the whole title.

**Why ON DELETE CASCADE?**
A rating, an episode row or an alternative title has no meaning without its title. Deleting a title
removes its dependent rows instead of leaving orphans.

### Data loading (Anup)

**Why not load all the data?**
The full files have more than 200 million rows and would make every experiment slow. Keeping titles
with at least 1,000 votes, plus their series and episodes, keeps all answers the same, because all our
thresholds are far higher.

**Why staging tables?**
IMDb's files contain stray quote characters and `\N` for NULL. We copy everything as text first, in
CSV mode with a quote character that never occurs, and do all typing and cleaning in SQL. A bad value
then never stops the bulk copy.

**Why one transaction for the load?**
Atomicity: if anything fails halfway, for example a constraint violation in row 10 million, the
database stays in its previous consistent state.

**What went wrong with UNLOGGED tables?**
Unlogged tables are fast because they skip the write-ahead log, but PostgreSQL empties them after a
crash. When the container stopped mid-load, the staging data was gone. We kept them unlogged for speed
but made the load short enough with the pre-filter.

### SQL queries

**Q1 (Anup): why does it return only 4 movies?**
The conditions together are strict: a movie, after 2015, rating above 8.5 and at least 100,000 votes.
B3 gives the same four with an intersection and no join.

**Q2 (Dabo): why a CTE with LIMIT before the join to directors?**
The top 10 must be chosen per movie. If we joined directors first, a movie with two directors would
count twice and could push another movie out of the top 10.

**Q3 (Anup): why is News the top genre?**
It has only 29 movies. An average over a small group is very sensitive. It shows why the number of
movies is reported next to the average.

**Q4 (Dabo): why DISTINCT in the CTE?**
The same actor can be listed more than once for one title, under different ordering numbers. In our
data that happens for about 347,000 actor–title pairs. Without DISTINCT, those movies would be counted
twice.

**Q5 (Anup): what is the difference between NOT EXISTS, EXCEPT and HAVING MIN?**
All three compute the set difference and return 4,412 directors. NOT EXISTS runs as a hash anti-join,
EXCEPT as a HashSetOp Except over two join subtrees, and HAVING MIN(rating) ≥ 7.0 as one grouping.
Note that NOT IN would be risky if the subquery could return NULL; NOT EXISTS has no such problem.

**Q6 (Dabo): how did you find people who both directed and acted?**
As an intersection: the (person, title) pairs from title_director INTERSECT the pairs from
title_principal with category actor or actress. Version B writes the same thing as an equi-join on
both columns. It finds 28,830 pairs; Doug Walker leads with 976 titles.

**Q7 (Anup): how do you find the best episode of each series?**
ROW_NUMBER partitioned by series, ordered by rating, and keep row 1. Version B uses PostgreSQL's
DISTINCT ON. The season count uses COUNT(DISTINCT season_number).

**Q8 (Dabo): why COUNT(DISTINCT region)?**
A movie has many alternative titles, often several per region. Without DISTINCT we would count titles,
not regions.

**Q9 (Anup): why is the correlated subquery so slow?**
It is re-executed for every outer row (SubPlan 1, 230 times), and each run aggregates over thousands
of movies. The CTE computes each genre-decade average once; the window function computes them in one
pass. 11.3 s against 0.2 s.

**Q10 (Dabo): ROW_NUMBER, RANK or DENSE_RANK?**
ROW_NUMBER gives exactly three rows per year. RANK would give more than three when ratings tie. We
also order by votes as a tie-breaker, so the result is deterministic.

**What is the difference between WHERE and HAVING?**
WHERE filters rows before grouping; HAVING filters groups after the aggregates are computed. In
relational algebra HAVING is a selection σ applied on top of the grouping γ.

### Relational algebra (Anup)

**How do you write NOT EXISTS in relational algebra?**
As a set difference: the candidates minus the ones that have a matching row. That is how Lecture 7
writes it, and it is what PostgreSQL's anti-join computes.

**What has no relational algebra equivalent?**
ORDER BY, LIMIT and window functions. Relational algebra works on sets, which have no order. We wrote
those parts in words, for example "the 10 tuples with the highest rating".

**What is the difference between ⋈ and ⋈θ?**
⋈ is the natural join on the attributes with the same name, like tconst. ⋈θ joins on any condition,
which we need when the column names differ or for a non-equality condition.

**Does projection remove duplicates?**
In relational algebra yes, because relations are sets. In SQL no, unless you write DISTINCT. B4 shows
this.

### Query plans and indexes (Anup)

**How do you read a query plan?**
From the most indented line upwards: each step feeds the one above it. EXPLAIN shows the estimate,
EXPLAIN ANALYZE runs the query and adds real times and row counts.

**Which indexes did you add, and why those?**
Seven B-tree indexes on columns our queries filter or join on: rating(num_votes, average_rating),
title(title_type, start_year), person(primary_name), and the foreign keys title_principal(nconst),
title_director(nconst), episode(parent_tconst) and title_genre(genre_id).

**Why not index everything?**
Indexes help only selective lookups. Queries that read most of a table, like Q3, Q4 and Q8, still use
sequential scans with hash joins, and the optimizer correctly ignores the indexes. Each index costs
space (137 MB for one) and slows every insert and update.

**Why doesn't PostgreSQL index foreign keys automatically?**
It indexes primary keys and UNIQUE columns, not foreign keys. That's why we added the indexes on
title_principal(nconst) and similar columns ourselves.

**Hash join, merge join or nested loop: when does the planner pick which?**
Nested loop when one side is small and the other has an index. Hash join for large unsorted inputs,
which is our most common case. Merge join when both inputs are already sorted on the join key.

### Transactions (Dabo)

**What did you demonstrate?**
Four cases: inserting a movie with its rating and genres atomically; a failing statement aborting the
whole transaction until ROLLBACK; a savepoint that undoes only a failed genre insert; and two
concurrent votes made safe with SELECT … FOR UPDATE.

**Why FOR UPDATE? Which isolation level?**
A vote reads the current average and writes a new one. Under READ COMMITTED, two concurrent votes
could both read the old value, and one update would be lost. FOR UPDATE locks the row, so the second
transaction waits and then sees the first one's result. Our Java test runs this with two threads and
checks that both votes count.

**Could you use SERIALIZABLE instead?**
Yes. Then one of the two transactions would fail with a serialization error and would have to be
retried by the application. FOR UPDATE makes the second one wait instead, which is simpler here.

**What does ACID mean in your project?**
Atomicity: the one-transaction load and the movie insert. Consistency: the constraints. Isolation: the
concurrent vote. Durability: committed data survives a restart. The lost load showed what happens
without durability: unlogged tables.

### The application, testing and Docker (Dabo, Anup supports)

**What does the application do?**
It runs all queries with changeable parameters, shows the SQL, relational algebra and query plans, and
offers a REST API. It is a Spring Boot app in Java 21.

**How do you know your answers are correct?**
The automated tests check that each answer satisfies its question, for example every Q1 row has a
rating above 8.5, and that alternative versions agree: NOT EXISTS, EXCEPT and HAVING; INTERSECT and
JOIN; CTE, correlated and window; ROW_NUMBER and LATERAL. We also spot-checked answers on imdb.com.

**Is it safe against SQL injection?**
Yes. Users only change parameter values, which are passed as bound parameters, never pasted into the
SQL text. Each query also has a timeout and a row limit.

**How do you run it?**
`docker compose up -d` starts the database and the app together; the app waits until the database is
ready. Then open http://localhost:8080.

### Use of AI (Both)

**How did you use AI?**
We used Claude, through the Claude Code tool. It helped plan the steps and draft the DDL, the loading
scripts, the SQL and its alternative versions, the Java application with its tests, the figure scripts
and a first draft of the report.

**How did you make sure the AI's work was correct?**
We ran every SQL script ourselves; all results come from real runs. Alternative versions of each
question must return the same result, and the tests check this automatically. We spot-checked answers
on imdb.com, and we reviewed and edited everything. The checks did find mistakes: the Q5 test
comparison and the Q9 timeout.

**Can you explain your queries without the AI?**
Yes. Each of us owns five questions and can explain the SQL, the relational algebra and the plan. (Be
ready to explain one of your own questions on the spot.)

### Work division (Both)

**How did you divide the work?**
The ten questions alternately: Anup the odd ones, Dabo the even ones, each with SQL, relational algebra
and plan analysis. Anup led the schema, data loading and indexes. Dabo led the ER design, transactions
and constraint tests. The domain, the questions, the application, the report and the slides we did
together, and we reviewed each other's queries.

---

## If you get a question you can't answer

Say what you do know, and say how you would find out: "I'm not sure. I would check it with EXPLAIN
ANALYZE" or "I would look at the PostgreSQL documentation for that." That is a better answer than a
guess.
