#!/usr/bin/env node
/**
 * Generate TypeScript types from OpenAPI spec.
 *
 * Usage: npm run gen:types
 *
 * This script fetches the OpenAPI spec from the backend server
 * and generates TypeScript types in src/types/api.d.ts
 */

import { writeFileSync } from "fs";
import { dirname, join } from "path";
import { fileURLToPath } from "url";

const __dirname = dirname(fileURLToPath(import.meta.url));
const OUTPUT_PATH = join(__dirname, "..", "src", "types", "api.d.ts");

const OPENAPI_URL =
  process.env.OPENAPI_URL ?? "http://localhost:8000/openapi.json";

/**
 * Map OpenAPI types to TypeScript types
 * @param {object} schema - OpenAPI schema object
 * @param {object} schemas - All schemas for reference resolution
 * @returns {string} TypeScript type string
 */
function schemaToTs(schema, schemas) {
  if (!schema) return "unknown";

  if (schema.$ref) {
    const refName = schema.$ref.split("/").pop();
    return refName ?? "unknown";
  }

  if (schema.allOf) {
    return schema.allOf.map((s) => schemaToTs(s, schemas)).join(" & ");
  }

  if (schema.oneOf) {
    return schema.oneOf.map((s) => schemaToTs(s, schemas)).join(" | ");
  }

  if (schema.anyOf) {
    return schema.anyOf.map((s) => schemaToTs(s, schemas)).join(" | ");
  }

  if (schema.enum) {
    return schema.enum.map((v) => JSON.stringify(v)).join(" | ");
  }

  if (schema.const !== undefined) {
    return JSON.stringify(schema.const);
  }

  switch (schema.type) {
    case "string":
      return "string";
    case "integer":
    case "number":
      return "number";
    case "boolean":
      return "boolean";
    case "null":
      return "null";
    case "array":
      return `${schemaToTs(schema.items, schemas)}[]`;
    case "object": {
      if (
        schema.additionalProperties &&
        typeof schema.additionalProperties === "object"
      ) {
        return `Record<string, ${schemaToTs(schema.additionalProperties, schemas)}>`;
      }
      if (!schema.properties) {
        return "Record<string, unknown>";
      }
      const props = Object.entries(schema.properties)
        .map(([key, prop]) => {
          const optional =
            !schema.required || !schema.required.includes(key) ? "?" : "";
          return `  ${key}${optional}: ${schemaToTs(prop, schemas)};`;
        })
        .join("\n");
      return `{\n${props}\n}`;
    }
    default:
      return "unknown";
  }
}

/**
 * Generate TypeScript interfaces from OpenAPI schemas
 * @param {object} schemas - OpenAPI schemas object
 * @returns {string[]} Array of TypeScript interface declarations
 */
function generateInterfaces(schemas) {
  const interfaces = [];

  for (const [name, schema] of Object.entries(schemas)) {
    if (schema.enum) {
      const values = schema.enum.map((v) => JSON.stringify(v)).join(" | ");
      interfaces.push(`export type ${name} = ${values};`);
    } else if (schema.type === "object" || schema.properties) {
      const props = [];
      if (schema.properties) {
        for (const [propName, propSchema] of Object.entries(schema.properties)) {
          const optional =
            !schema.required || !schema.required.includes(propName) ? "?" : "";
          const tsType = schemaToTs(propSchema, schemas);
          props.push(`  ${propName}${optional}: ${tsType};`);
        }
      }
      interfaces.push(
        `export interface ${name} {\n${props.join("\n")}\n}`
      );
    } else {
      interfaces.push(`export type ${name} = ${schemaToTs(schema, schemas)};`);
    }
  }

  return interfaces;
}

/**
 * Main function to fetch OpenAPI spec and generate types
 */
async function main() {
  process.stdout.write(`Fetching OpenAPI spec from ${OPENAPI_URL}...\n`);

  const response = await fetch(OPENAPI_URL);
  if (!response.ok) {
    throw new Error(`Failed to fetch OpenAPI spec: ${response.status} ${response.statusText}`);
  }

  const spec = await response.json();
  process.stdout.write(`Generating types from OpenAPI spec v${spec.info?.version ?? "unknown"}...\n`);

  const schemas = spec.components?.schemas ?? {};
  const interfaces = generateInterfaces(schemas);

  const output = `/**
 * Auto-generated API types from OpenAPI spec.
 * Run \`npm run gen:types\` to regenerate.
 * 
 * Generated from: ${OPENAPI_URL}
 * Generated at: ${new Date().toISOString()}
 */

/* eslint-disable @typescript-eslint/no-empty-object-type */

${interfaces.join("\n\n")}
`;

  writeFileSync(OUTPUT_PATH, output, "utf-8");
  process.stdout.write(`Types written to ${OUTPUT_PATH}\n`);
}

main().catch((err) => {
  process.stderr.write(`Error: ${err.message}\n`);
  process.exit(1);
});
