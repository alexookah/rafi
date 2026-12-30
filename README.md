# Το ράφι της διεύθυνσης

Δημιουργία: Αλέξανδρος Πασσαλίδης

1. Φτιάξε ένα νέο δημόσιο repository με όνομα `rafi`.
2. Settings, Pages, Source: διάλεξε **GitHub Actions**.
3. Settings, Secrets and variables, Actions, New repository secret. Όνομα `FIRECRAWL_API_KEY`, τιμή το κλειδί από το firecrawl.dev. Το κλειδί δεν μπαίνει ποτέ σε αρχείο.
4. Code, Add file, Upload files: σύρε μέσα όλα τα περιεχόμενα του φακέλου, μαζί με τον φάκελο `.github`, και πάτα Commit changes.
5. Actions, «Ενημέρωση σελίδας», Run workflow: πρώτη δοκιμή του ρομπότ.

Το ρομπότ τρέχει κάθε καθημερινή πρωί. Ό,τι βάζει μόνο του γράφει «Αυτόματη περίληψη, δεν έχει ελεγχθεί ακόμη». Για να φύγει η σημείωση, σβήνεις το `"auto": 1` της εγγραφής στο `index.html`.
