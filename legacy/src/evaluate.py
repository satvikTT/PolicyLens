
import json


def load_gold(path):
    questions = []

    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                questions.append(json.loads(line))

    return questions


def evaluate(search_function, gold_questions, k=5):
    results = []

    for item in gold_questions:
        query = item["question"]
        relevant_pages = item["relevant"]

        retrieved = search_function(query, k=k)

        found_rank = None

        for rank, (chunk, score) in enumerate(retrieved, start=1):
            for relevant in relevant_pages:
                if (
                    chunk["doc"] == relevant["doc"]
                    and chunk["page"] == relevant["page"]
                ):
                    found_rank = rank
                    break

            if found_rank is not None:
                break

        results.append({
            "question": query,
            "found": found_rank is not None,
            "rank": found_rank
        })

    return results


def print_report(results):
    total = len(results)
    correct = sum(result["found"] for result in results)

    recall = correct / total if total else 0

    print("\nPOLICYLENS EVALUATION REPORT")
    print("-" * 35)
    print("Total questions:", total)
    print("Questions with relevant pages retrieved:", correct)
    print("Recall@5:", round(recall, 3))

    print("\nIndividual results:")

    for result in results:
        status = "FOUND" if result["found"] else "NOT FOUND"
        print(f"[{status}] {result['question']}")

        if result["rank"] is not None:
            print("  First relevant result rank:", result["rank"])
