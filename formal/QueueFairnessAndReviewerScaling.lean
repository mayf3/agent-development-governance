/-
  QueueFairnessAndReviewerScaling.lean
  Module 7 of the Autonomous Multi-Agent Platform Formal Verification Suite.

  Proves:
  1. Single-point reviewer starvation when cron arrivals saturate a shared unreserved queue.
  2. Reserved review capacity guarantees strictly positive review throughput.
  3. Domain-sharded reviewer pools scale review throughput linearly with pool size.
  4. Bounded verify SLA timeout with fallback reassignment caps single-reviewer wait time.
  5. End-to-end queue fairness and reviewer scaling liveness closure.

  Zero sorry, zero custom axioms. Lean 4.37.1 verified.
-/

namespace QueueFairnessAndReviewerScaling

/-- Capacity and arrival model for a review/approval queue (e.g., HR verify vs cron patrol). -/
structure QueueConfig where
  cronArrivals        : Nat
  reviewArrivals      : Nat
  serviceRate         : Nat
  reservedReviewSlots : Nat
  reviewerPoolSize    : Nat
  deriving Repr

/-- Effective review slots available on a single unreserved reviewer when cron preempts first. -/
def unreservedReviewThroughput (q : QueueConfig) : Nat :=
  q.serviceRate - q.cronArrivals

/-- Effective review slots when `reservedReviewSlots` are strictly fenced off for `verify`. -/
def reservedReviewThroughput (q : QueueConfig) : Nat :=
  if q.reservedReviewSlots ≤ q.serviceRate then
    q.reservedReviewSlots
  else
    q.serviceRate

/-- Total review throughput across `reviewerPoolSize` domain-sharded reviewers. -/
def shardedReviewThroughput (q : QueueConfig) : Nat :=
  q.reviewerPoolSize * reservedReviewThroughput q

/-- State of a workbench ticket waiting in the `verify` node. -/
structure VerifyTicket where
  waitMinutes               : Nat
  slaMinutes                : Nat
  fallbackReviewerAvailable : Bool
  deriving Repr

/-- Policy predicate: reassign to a fallback/domain reviewer once wait reaches SLA. -/
def mustReassign (t : VerifyTicket) : Bool :=
  decide (t.slaMinutes > 0) && decide (t.waitMinutes ≥ t.slaMinutes) && t.fallbackReviewerAvailable

/-- Effective wait time on a single reviewer under bounded SLA reassignment. -/
def boundedSingleReviewerWait (t : VerifyTicket) : Nat :=
  if mustReassign t then t.slaMinutes else t.waitMinutes

/--
  Theorem 1 (Single-Point Starvation):
  If a single shared reviewer (`reservedReviewSlots = 0`) receives cron arrivals at or above
  its service rate, effective review throughput collapses to 0 and review backlog strictly grows
  whenever new review items arrive.
-/
theorem single_point_starvation
    (q : QueueConfig)
    (h_sat : q.serviceRate ≤ q.cronArrivals)
    (h_arr : q.reviewArrivals > 0) :
    unreservedReviewThroughput q = 0 ∧
    q.reviewArrivals - unreservedReviewThroughput q = q.reviewArrivals ∧
    q.reviewArrivals - unreservedReviewThroughput q > 0 := by
  have hzero : q.serviceRate - q.cronArrivals = 0 := Nat.sub_eq_zero_of_le h_sat
  refine ⟨hzero, ?_, ?_⟩
  · simp [unreservedReviewThroughput, hzero]
  · simp [unreservedReviewThroughput, hzero, h_arr]

/--
  Theorem 2 (Reserved Capacity Anti-Starvation):
  Reserving at least 1 dedicated slot for `verify` (`1 ≤ reservedReviewSlots ≤ serviceRate`)
  guarantees strictly positive review throughput regardless of arbitrarily large `cronArrivals`.
-/
theorem reserved_capacity_guarantees_progress
    (q : QueueConfig)
    (h_pos : q.reservedReviewSlots ≥ 1)
    (h_le  : q.reservedReviewSlots ≤ q.serviceRate) :
    reservedReviewThroughput q ≥ 1 ∧
    reservedReviewThroughput q = q.reservedReviewSlots := by
  simp [reservedReviewThroughput, h_le, h_pos]

/--
  Theorem 3 (Domain-Sharded Reviewer Scaling):
  With `k ≥ 1` domain-sharded reviewers each reserving `r ≥ 1` review slots (`r ≤ serviceRate`),
  total platform review throughput scales linearly as `k * r ≥ k` and is strictly positive (`≥ 1`).
-/
theorem domain_sharding_scales_throughput
    (q : QueueConfig)
    (h_pool : q.reviewerPoolSize ≥ 1)
    (h_pos  : q.reservedReviewSlots ≥ 1)
    (h_le   : q.reservedReviewSlots ≤ q.serviceRate) :
    shardedReviewThroughput q = q.reviewerPoolSize * q.reservedReviewSlots ∧
    shardedReviewThroughput q ≥ q.reviewerPoolSize ∧
    shardedReviewThroughput q ≥ 1 := by
  have hres : reservedReviewThroughput q = q.reservedReviewSlots := by
    simp [reservedReviewThroughput, h_le]
  have hge : q.reviewerPoolSize * q.reservedReviewSlots ≥ q.reviewerPoolSize := by
    calc
      q.reviewerPoolSize = q.reviewerPoolSize * 1 := (Nat.mul_one _).symm
      _ ≤ q.reviewerPoolSize * q.reservedReviewSlots := Nat.mul_le_mul_left _ h_pos
  refine ⟨by simp [shardedReviewThroughput, hres], ?_, ?_⟩
  · simp [shardedReviewThroughput, hres, hge]
  · simp [shardedReviewThroughput, hres]
    exact Nat.le_trans h_pool hge

/--
  Theorem 4 (Bounded Verify SLA Reassignment):
  Whenever `slaMinutes > 0` and a fallback reviewer is available, any ticket whose wait time
  reaches `slaMinutes` triggers reassignment, bounding single-reviewer wait time to `≤ slaMinutes`.
-/
theorem bounded_verify_reassignment_prevents_stall
    (t : VerifyTicket)
    (h_sla : t.slaMinutes > 0)
    (h_fb  : t.fallbackReviewerAvailable = true) :
    boundedSingleReviewerWait t ≤ t.slaMinutes := by
  unfold boundedSingleReviewerWait mustReassign
  by_cases h_wait : t.waitMinutes ≥ t.slaMinutes
  · simp [h_sla, h_wait, h_fb]
  · have h_lt : t.waitMinutes < t.slaMinutes := Nat.lt_of_not_ge h_wait
    simp [h_sla, h_wait, h_fb, Nat.le_of_lt h_lt]

/--
  Theorem 5 (End-to-End Queue Fairness & Reviewer Scaling Liveness):
  Combining reserved verify slots, domain-sharded reviewer pools, and bounded SLA reassignment
  simultaneously guarantees:
  (a) strictly positive sharded review throughput (immune to cron bursts), and
  (b) bounded single-reviewer wait time `≤ slaMinutes`.
-/
theorem queue_fairness_and_scaling_liveness
    (q : QueueConfig)
    (t : VerifyTicket)
    (h_pool : q.reviewerPoolSize ≥ 1)
    (h_pos  : q.reservedReviewSlots ≥ 1)
    (h_le   : q.reservedReviewSlots ≤ q.serviceRate)
    (h_sla  : t.slaMinutes > 0)
    (h_fb   : t.fallbackReviewerAvailable = true) :
    shardedReviewThroughput q ≥ 1 ∧
    boundedSingleReviewerWait t ≤ t.slaMinutes := by
  have h1 := domain_sharding_scales_throughput q h_pool h_pos h_le
  have h2 := bounded_verify_reassignment_prevents_stall t h_sla h_fb
  exact ⟨h1.2.2, h2⟩

end QueueFairnessAndReviewerScaling
