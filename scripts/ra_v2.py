"""Relational algebra of every query in the notation of Lecture 7 (v2).

Lecture 7 operators: σ, π (set semantics: removes duplicates), ρ with ↦, ×, ⋈ (natural),
⋈_θ (theta), ∪, ∩, −, ':=' for intermediate results, ≡, and the grouping extension
γ_{G ; f(…)↦a}. Conditions use ∧ ∨ ¬ and comparisons. Subscripts are written _{…}.
ORDER BY, LIMIT and window functions have no RA operator.

Used by build_report.py (subscripts typeset) and by apply_ra_v2.py (SQL comments, app).
"""

RA = {
    "b1": ["π_{tconst, primary_title, start_year}(σ_{title_type='movie' ∧ start_year>2015}(title))"],
    "b2": ["π_{tconst, average_rating, num_votes}(σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))"],
    "b3": ["π_{tconst}(σ_{title_type='movie' ∧ start_year>2015}(title)) ∩ π_{tconst}(σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))"],
    "b4": ["π_{title_type}(title)"],
    "b5": ["γ_{title_type ; count(∗)↦n}(title)"],
    "q1": ["π_{primary_title, start_year, average_rating, num_votes}(σ_{title_type='movie' ∧ start_year>2015}(title) ⋈ σ_{average_rating>8.5 ∧ num_votes≥100000}(rating))"],
    "q2": ["M := σ_{title_type='movie' ∧ num_votes>500000}(title ⋈ rating)",
           "Top10 := the 10 tuples of M with the highest average_rating   (ORDER BY … LIMIT: beyond RA)",
           "π_{primary_title, primary_name}(Top10 ⋈ title_director ⋈ person)"],
    "q3": ["γ_{name ; avg(average_rating)↦avg_rating, count(∗)↦movies}(σ_{title_type='movie'}(title) ⋈ rating ⋈ title_genre ⋈ genre)"],
    "q4": ["AM := π_{nconst, tconst}(σ_{category='actor' ∨ category='actress'}(title_principal) ⋈ σ_{title_type='movie'}(title))",
           "π_{primary_name, movies, avg_rating}(σ_{movies>50}(γ_{nconst ; count(∗)↦movies, avg(average_rating)↦avg_rating}(AM ⋈ rating)) ⋈ person)"],
    "q5": ["DM := title_director ⋈ σ_{title_type='movie'}(title) ⋈ rating",
           "π_{nconst}(DM) − π_{nconst}(σ_{average_rating<7.0}(DM))"],
    "q6": ["π_{nconst, tconst}(title_director) ∩ π_{nconst, tconst}(σ_{category='actor' ∨ category='actress'}(title_principal))"],
    "q7": ["Seasons := γ_{parent_tconst ; count(∗)↦seasons}(π_{parent_tconst, season_number}(episode))",
           "Episodes := γ_{parent_tconst ; count(∗)↦episodes}(episode)",
           "ER := π_{parent_tconst, tconst, average_rating}(episode ⋈ rating)",
           "Best := ER − π_{parent_tconst, tconst, average_rating}(ER ⋈_{parent_tconst=p2 ∧ average_rating<r2} ρ_{parent_tconst↦p2, tconst↦t2, average_rating↦r2}(ER))",
           "ρ_{tconst↦parent_tconst}(π_{tconst, primary_title}(σ_{title_type='tvSeries' ∨ title_type='tvMiniSeries'}(title))) ⋈ Seasons ⋈ Episodes ⋈ Best"],
    "q8": ["M := σ_{title_type='movie'}(title)",
           "Reg := γ_{tconst ; count(region)↦regions}(π_{tconst, region}(M ⋈ title_aka))",
           "Lang := γ_{tconst ; count(language)↦languages}(π_{tconst, language}(M ⋈ title_aka))",
           "π_{primary_title, regions, languages}(M ⋈ Reg ⋈ Lang)"],
    "q9": ["MG := π_{tconst, primary_title, genre_id, decade, average_rating}(σ_{title_type='movie'}(title) ⋈ rating ⋈ title_genre)   (decade = start_year/10·10)",
           "Avg := γ_{genre_id, decade ; avg(average_rating)↦avg}(MG)",
           "σ_{average_rating>avg}(MG ⋈ Avg)"],
    "q10": ["M := π_{tconst, start_year, average_rating}(σ_{title_type='movie' ∧ start_year≥2000 ∧ start_year≤2024}(title ⋈ rating))",
            "B := γ_{tconst ; count(∗)↦better}(M ⋈_{start_year=y2 ∧ average_rating<r2} ρ_{tconst↦t2, start_year↦y2, average_rating↦r2}(M))",
            "Top3 := (π_{tconst}(M) − π_{tconst}(B)) ∪ π_{tconst}(σ_{better<3}(B))"],
}

NOTATION = ("Notation (Lecture 7): σ selection, π projection (removes duplicates), ρ rename with ↦, "
            "× product, ⋈ natural join, ⋈_θ theta join, ∪ ∩ − set operators, := names an intermediate "
            "result, γ_{G ; f↦a} grouping and aggregation (extension). ORDER BY, LIMIT and window "
            "functions have no RA operator.")


def plain(key):
    """One-line form for SQL comments and the app."""
    return " ;  ".join(RA[key])
