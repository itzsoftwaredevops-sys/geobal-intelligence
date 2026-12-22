import type { OnDeviceOnnxGateStatus } from "@geobal/shared-types";

export const MAX_MOBILE_ONNX_BYTES = 15 * 1024 * 1024;

export interface ValidatedOnnxManifest {
  modelVersion: string;
  artifactBytes: number;
  sha256: string;
  independentEvalPassed: boolean;
}

export function isWebAssemblyAvailable(): boolean {
  return typeof WebAssembly === "object" && typeof WebAssembly.validate === "function";
}

export function evaluateOnDeviceOnnxGate(input: {
  webAssemblyAvailable: boolean;
  validatedManifest: ValidatedOnnxManifest | null;
}): OnDeviceOnnxGateStatus {
  if (!input.validatedManifest) {
    return {
      status: "NOT_TRAINED",
      enabled: false,
      webAssemblySupported: input.webAssemblyAvailable,
      modelVersion: null,
      artifactBytes: null,
      maxAllowedBytes: MAX_MOBILE_ONNX_BYTES,
      reason:
        "No validated compact ONNX model artifact exists yet. On-device inference stays strictly disabled (NOT_TRAINED)."
    };
  }

  if (!input.webAssemblyAvailable) {
    return {
      status: "MODEL_UNAVAILABLE",
      enabled: false,
      webAssemblySupported: false,
      modelVersion: input.validatedManifest.modelVersion,
      artifactBytes: input.validatedManifest.artifactBytes,
      maxAllowedBytes: MAX_MOBILE_ONNX_BYTES,
      reason: "Device browser lacks WebAssembly support required for compact ONNX execution."
    };
  }

  if (
    !input.validatedManifest.independentEvalPassed ||
    !/^[a-f0-9]{64}$/i.test(input.validatedManifest.sha256)
  ) {
    return {
      status: "MODEL_UNAVAILABLE",
      enabled: false,
      webAssemblySupported: true,
      modelVersion: input.validatedManifest.modelVersion,
      artifactBytes: input.validatedManifest.artifactBytes,
      maxAllowedBytes: MAX_MOBILE_ONNX_BYTES,
      reason: "Model manifest failed independent evaluation or SHA-256 integrity verification."
    };
  }

  if (input.validatedManifest.artifactBytes > MAX_MOBILE_ONNX_BYTES) {
    return {
      status: "MODEL_UNAVAILABLE",
      enabled: false,
      webAssemblySupported: true,
      modelVersion: input.validatedManifest.modelVersion,
      artifactBytes: input.validatedManifest.artifactBytes,
      maxAllowedBytes: MAX_MOBILE_ONNX_BYTES,
      reason: "Compact ONNX artifact exceeds 15 MB mobile download budget."
    };
  }

  return {
    status: "PREDICTED",
    enabled: true,
    webAssemblySupported: true,
    modelVersion: input.validatedManifest.modelVersion,
    artifactBytes: input.validatedManifest.artifactBytes,
    maxAllowedBytes: MAX_MOBILE_ONNX_BYTES,
    reason: "Validated compact ONNX artifact meets mobile size, eval, and integrity gates."
  };
}
