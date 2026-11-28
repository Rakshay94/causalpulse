import { z } from "zod";

export const ExperimentResponseSchema = z.object({
  experiment_id: z.string(),
  srm_detected: z.boolean(),
  srm_p_value: z.number(),
  control_rate: z.number(),
  treatment_rate: z.number(),
  relative_uplift_pct: z.number(),
  z_stat: z.number(),
  p_value: z.number(),
  decision: z.enum(["SHIP_TREATMENT", "HOLD_NO_SIG", "BLOCK_SRM_DETECTED", "INSUFFICIENT_DATA"]),
  external_context: z.string(),
  executive_summary: z.string(),
  latency_ms: z.number(),
});

export type ExperimentResponse = z.infer<typeof ExperimentResponseSchema>;
