"""Official CDO 2027 eligibility: both independent seeds must pass."""
import math

def expected_policy():
    return {
        "consensus_total_disagreement_strict_lt": 1e-3,
        "communication_cost_per_node_le": 3_000_000,
        "communication_cost_definition": "message_events_plus_transmitted_individuals",
        "ranking_mode": "two_seed_both_valid_points_v1",
    }

def evaluate_seed_eligibility(total_disagreement, communication_cost_total, nodes, policy=None):
    policy = expected_policy() if policy is None else policy
    if policy != expected_policy():
        raise ValueError("Unexpected eligibility policy")
    if type(nodes) is not int or nodes <= 0:
        raise ValueError("Invalid node count")
    if type(total_disagreement) not in (int,float) or not math.isfinite(total_disagreement) or total_disagreement < 0:
        raise ValueError("Invalid disagreement")
    if type(communication_cost_total) is not int or communication_cost_total < 0:
        raise ValueError("Invalid communication cost")
    total_disagreement = float(total_disagreement)
    limit = nodes * policy["communication_cost_per_node_le"]
    consensus = total_disagreement < policy["consensus_total_disagreement_strict_lt"]
    communication = communication_cost_total <= limit
    reasons = []
    if not consensus:
        reasons.append("consensus_disagreement")
    if not communication:
        reasons.append("communication_cost")
    return {
        "total_disagreement": total_disagreement,
        "communication_cost_per_node": communication_cost_total / nodes,
        "communication_cost_limit_total": limit,
        "consensus_eligibility_pass": consensus,
        "communication_eligibility_pass": communication,
        "eligible_for_ranking": consensus and communication,
        "ineligibility_reasons": reasons,
    }

def evaluate_function_eligibility(seed_checks, policy=None):
    policy = expected_policy() if policy is None else policy
    if len(seed_checks) != 2 or policy != expected_policy():
        raise ValueError("Exactly two seeds and the official policy required")
    valid = [r for r in seed_checks if r.get("eligible_for_ranking") is True]
    count = len(valid)
    fitness = math.fsum(r["fitness"]/2 for r in valid) if count == 2 else None
    if fitness is not None and not math.isfinite(fitness):
        raise ValueError("Invalid fitness")
    return {
        "function_eligible": count == 2,
        "valid_seed_count": count,
        "valid_fitness": fitness,
        "function_ineligibility_reasons": [
            "seed_{}_{}".format(i, reason)
            for i,r in enumerate(seed_checks,1)
            for reason in r.get("ineligibility_reasons",[])
        ],
    }
