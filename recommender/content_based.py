import pandas as pd
from app.database import get_db
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import os
import re
import unicodedata

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)



def extract_skills_overlap(user_skills, job_skills, max_skills=3):
    user_set = {s.strip().lower() for s in user_skills.split(",")}
    job_set = {s.strip().lower() for s in job_skills.split(",")}
    
    overlap = sorted(user_set & job_set) 
    return overlap[:max_skills] 

def load_data():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT user_id, skills, preferred_category, experience_level,
               preferred_location, is_admin
        FROM users
    """)
    users = [dict(row) for row in cursor.fetchall()]

    cursor.execute("""
        SELECT opportunity_id, company_name, title, skills_required, category,
               experience_level, location, workplace_type
        FROM opportunities
    """)
    jobs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return (
        pd.DataFrame(users, columns=[
            "user_id", "skills", "preferred_category", "experience_level",
            "preferred_location", "is_admin"
        ]),
        pd.DataFrame(jobs, columns=[
            "opportunity_id", "company_name", "title", "skills_required",
            "category", "experience_level", "location", "workplace_type"
        ]),
    )

def build_vectorizer(job_skills):
    vectorizer =TfidfVectorizer(
        lowercase=True,
        token_pattern= r"[^,]+"
    )
    job_tfidf = vectorizer.fit_transform(job_skills)
    return vectorizer, job_tfidf

# Country choices can appear as a whole location or as one component of
# a provider's multi-location string. Keep legacy city preferences usable.
LOCATION_ALIASES = {
    "uk": "united kingdom", "u.k.": "united kingdom",
    "great britain": "united kingdom", "britain": "united kingdom",
    "usa": "united states", "us": "united states", "u.s.": "united states",
    "u.s.a.": "united states", "united states of america": "united states",
    "uae": "united arab emirates", "u.a.e.": "united arab emirates",
    "czech republic": "czechia", "turkey": "turkiye",
}


def normalize_location(value):
    key = "".join(c for c in unicodedata.normalize("NFD", str(value).strip().casefold())
                  if not unicodedata.combining(c))
    return LOCATION_ALIASES.get(key, key)


def location_matches(preference, location):
    wanted = normalize_location(preference)
    if not wanted or wanted == "anywhere":
        return True
    if pd.isna(location):
        return False
    if wanted == normalize_location(location):
        return True
    # Do not use substring matching: India must not match Indiana, for example.
    return any(wanted == normalize_location(part)
               for part in re.split(r"[,;|/()]", str(location)))


def recommend_jobs_for_user(user_id, top_n=5):
    users, jobs = load_data()
    
    

    # Get user row
    user_rows = users[users["user_id"] == user_id]

    if user_rows.empty:
        print(f" user {user_id} not found")
        return pd.DataFrame()

    user = user_rows.iloc[0]
    # --- ADMIN GUARD ---
# Admin users should never get recommendations
    if "is_admin" in user and user["is_admin"] == 1:
     return pd.DataFrame()
  

    # --- FILTERING (before similarity) ---
    # Try strict filtering first
    '''filtered_jobs = jobs[
     (jobs["category"] == user  ["preferred_category"]) &
     (jobs["experience_level"] == user["experience_level"])
    ]'''
    filtered_jobs = jobs.copy()

    preferred_location_value = user.get("preferred_location")
    preferred_location = (
        str(preferred_location_value).strip()
        if pd.notna(preferred_location_value)
        else ""
    )
    if preferred_location and preferred_location.casefold() != "anywhere":
        filtered_jobs = filtered_jobs[
            filtered_jobs["location"].map(lambda location: location_matches(preferred_location, location))
        ]

    if filtered_jobs.empty:
        return pd.DataFrame()

    # --- VECTORIZE ---
    vectorizer, job_tfidf = build_vectorizer(filtered_jobs["skills_required"])
    user_skills = user["skills"] if isinstance(user["skills"], str) else ""
    user_vector = vectorizer.transform([user_skills])


    # --- SIMILARITY ---
    similarities = cosine_similarity(user_vector, job_tfidf)[0]

    filtered_jobs = filtered_jobs.copy()
    filtered_jobs["score"] = similarities
    
    
    #soft filtering
    filtered_jobs["score"]= similarities
     
    #category filtering
    filtered_jobs.loc[
        filtered_jobs["category"] == user["preferred_category"],
        "score"] *=1.2
    
    #experience level filtering
    filtered_jobs.loc[
        filtered_jobs["experience_level"] == user["experience_level"],
        "score"] *=1.1
    
    ## adding explanation
    explanation=[]
    for _, row in filtered_jobs.iterrows():
        overlap =  extract_skills_overlap(
            user_skills = user_skills,
            job_skills = row['skills_required']
            
        )
        if overlap:
            explanation.append("matched on " + ",".join(overlap))
        else:
            explanation.append("matched on overall skill similarity")
            
    filtered_jobs['explanation'] = explanation


    # --- SORT & RETURN ---
    recommendations = filtered_jobs.sort_values(
        by="score",
        ascending=False
    ).head(top_n)
    
    


    expected_cols =[
        "opportunity_id",
        "company_name",
        "title",
        "location",
        "workplace_type",
        "score",
        "explanation"
    ]
    
     
    
    return recommendations

if __name__ == "__main__":
    conn = get_db()
    first_user_id = conn.execute("SELECT user_id FROM users LIMIT 1").fetchone()[0]
    conn.close()
    
    print(f"Testing with user_id={first_user_id}")
    recs = recommend_jobs_for_user(user_id=first_user_id, top_n=5)
    print(recs)
     
