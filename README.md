<p align="center">
  <img src="https://readme-typing-svg.demolab.com?font=Segoe+UI&weight=700&size=30&duration=3000&pause=800&color=38BDF8&center=true&vCenter=true&width=800&height=80&lines=CodeAlpha+Cloud+Computing;Data+Redundancy+Removal;SQL+Injection+Protection;Cloud+Bus+Pass+System;Chatbot" alt="Animated list of CodeAlpha Cloud Computing projects">
</p>

# CodeAlpha Cloud Computing Projects

Project plan for the four tasks in the CodeAlpha Cloud Computing internship: data redundancy removal, SQL injection protection, a cloud bus pass system and a chatbot.

## Contents

1. [Data Redundancy Removal System](#1-data-redundancy-removal-system)
2. [Data Leak Protection Against SQL Injection](#2-data-leak-protection-against-sql-injection)
3. [Cloud-Based Bus Pass System](#3-cloud-based-bus-pass-system)
4. [Chatbot](#4-chatbot)
5. [Submission Checklist](#submission-checklist)

## 1. Data Redundancy Removal System

**Goal:** Add only unique and verified records to a cloud database.

**Features**
- Validate and normalize every new record.
- Compare a record hash with existing data to find exact duplicates.
- Use similarity matching to flag possible duplicates for review.
- Classify flagged records as redundant or false positive.
- Enforce a unique constraint in the database.

```mermaid
flowchart LR
    A[New data] --> B[Validate] --> C{Match found?}
    C -- No --> D[(Store)]
    C -- Exact --> E[Reject]
    C -- Similar --> F[Review]
    F -- False positive --> D
    F -- Redundant --> E
```

## 2. Data Leak Protection Against SQL Injection

**Goal:** Protect user data with two layers of security.

**Features**
- Layer 1: input validation and parameterized queries.
- Layer 2: a signed, short-lived capability code that limits what each request can access.
- Passwords stored as salted Argon2 or bcrypt hashes.
- Sensitive information encrypted with AES-256-GCM, with keys kept in a key management service.
- Least-privilege database accounts, HTTPS and logging of suspicious requests.

```mermaid
flowchart LR
    A[User] -->|HTTPS| B[Input validation] --> C[Capability check] --> D[Parameterized query] --> E[(Encrypted data)]
```

## 3. Cloud-Based Bus Pass System

**Goal:** Book passes and tickets online with reliable pricing.

**Features**
- User registration, route selection and booking.
- Fares calculated on the server to prevent incorrect pricing.
- Digital QR passes linked to the user account to reduce loss and theft.
- Signed QR codes, checked online to stop reuse.
- Load balancing and auto scaling for high traffic.

```mermaid
flowchart LR
    A[Passenger] --> B[Load balancer] --> C[Auto-scaled servers] --> D[(Database)]
    C --> E[QR pass]
```

## 4. Chatbot

**Goal:** Give instant answers to visitors on a website.

**Features**
- Retrieval-based model trained on predefined intents and sample questions.
- Fallback reply when confidence is low.
- Embeddable website chat widget.
- Accuracy testing and user feedback collection.

```mermaid
flowchart LR
    A[Website widget] --> B[API] --> C[Intent matching] --> D[Response]
```

## Suggested Tech Stack

| Layer | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python with Flask |
| Database | PostgreSQL |
| Chatbot | scikit-learn (TF-IDF) |
| Deployment | Docker on AWS, Azure or Google Cloud |

## Submission Checklist

- [ ] Complete at least two or three tasks.
- [ ] Upload source code to GitHub as `CodeAlpha_ProjectName`.
- [ ] Share your internship status on LinkedIn and tag @CodeAlpha.
- [ ] Post a video explanation on LinkedIn with the repository link.
- [ ] Submit through the official submission form.

## Author

Kartik Patra | [GitHub](https://github.com/LogicLearner9889) | [LinkedIn](https://linkedin.com/in/kartik-patra-2401a63a8)
