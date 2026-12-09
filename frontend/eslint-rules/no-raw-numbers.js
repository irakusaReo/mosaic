/**
 * mosaic/no-raw-numbers (07 "Data and state"): data views must render numbers only through
 * <Figure value source ci?>, so every number on screen carries its source label.
 *
 * Reports, inside JSX children (not attributes):
 *  - text containing a standalone number ("47 counties", "12.5%");
 *  - numeric literals and template literals that contain numbers or numeric expressions;
 *  - number-formatting calls (toFixed, toLocaleString, toPrecision, Intl.NumberFormat#format);
 *  - with type information, any expression whose type is number or bigint (also in unions).
 * Allowed: anything inside <Figure>, <time> or an element with a data-source attribute, digits that are part of a word ("V2", "P10"), and
 * broad slot types such as ReactNode (children), which are checked where they are written.
 */
import ts from "typescript";

// A digit that starts a number: not part of a word ("V2", "ADM1") or a hyphenated name ("SHA-256").
const DIGIT = /(?<![\p{L}\p{N}_]|\p{L}-)[-+−]?\d/u;
const FORMAT_CALLS = new Set(["toFixed", "toLocaleString", "toPrecision", "format", "formatToParts"]);

/** @type {import("eslint").Rule.RuleModule} */
export default {
  meta: {
    type: "problem",
    docs: { description: "Render numbers in data views only through <Figure>" },
    schema: [{ type: "object", properties: { figureName: { type: "string" } }, additionalProperties: false }],
    messages: {
      raw: "Raw number rendered outside <Figure>. Use <Figure value={…} source={releaseId | 'synthetic'} /> so it carries a source label.",
    },
  },
  create(context) {
    const figureName = context.options[0]?.figureName ?? "Figure";
    const services = context.sourceCode.parserServices;
    const checker = services?.program ? services.program.getTypeChecker() : null;

    // Allowed containers: <Figure>, <time> (dates), and any element carrying a data-source
    // attribute (release IDs, fact citations, charts), which labels its own source.
    const insideFigure = (node) => {
      for (let p = node.parent; p; p = p.parent) {
        if (p.type !== "JSXElement" || p.openingElement.name.type !== "JSXIdentifier") continue;
        const name = p.openingElement.name.name;
        if (name === figureName || name === "time") return true;
        if (p.openingElement.attributes.some((a) => a.type === "JSXAttribute" && a.name.name === "data-source")) return true;
      }
      return false;
    };

    const isNumericType = (node) => {
      if (!checker || !services.esTreeNodeToTSNodeMap) return false;
      const tsNode = services.esTreeNodeToTSNodeMap.get(node);
      if (!tsNode) return false;
      const type = checker.getTypeAtLocation(tsNode);
      const parts = (type.isUnion() ? type.types : [type]).filter(
        (t) => (t.flags & (ts.TypeFlags.Null | ts.TypeFlags.Undefined | ts.TypeFlags.Void | ts.TypeFlags.BooleanLike)) === 0,
      );
      // Broad slot types such as ReactNode include number but also elements; only primitive
      // unions (number, string | number, …) are known to render a number.
      if (parts.some((t) => (t.flags & (ts.TypeFlags.Object | ts.TypeFlags.Any | ts.TypeFlags.Unknown)) !== 0)) return false;
      return parts.some((t) => (t.flags & (ts.TypeFlags.NumberLike | ts.TypeFlags.BigIntLike)) !== 0);
    };

    /** Does this expression, rendered as a JSX child, put a number on screen? */
    const rendersNumber = (e) => {
      switch (e.type) {
        case "Literal":
          return typeof e.value === "number" || typeof e.value === "bigint" || (typeof e.value === "string" && DIGIT.test(e.value));
        case "TemplateLiteral":
          return e.quasis.some((q) => DIGIT.test(q.value.cooked ?? "")) || e.expressions.some(rendersNumber);
        case "ConditionalExpression":
          return rendersNumber(e.consequent) || rendersNumber(e.alternate);
        case "LogicalExpression":
          return rendersNumber(e.right) || (e.operator !== "&&" && rendersNumber(e.left));
        case "CallExpression": {
          const c = e.callee;
          if (c.type === "MemberExpression" && c.property.type === "Identifier" && FORMAT_CALLS.has(c.property.name)) return true;
          return isNumericType(e);
        }
        case "JSXElement":
        case "JSXFragment":
          return false;
        default:
          return isNumericType(e);
      }
    };

    return {
      JSXText(node) {
        if (DIGIT.test(node.value) && !insideFigure(node)) context.report({ node, messageId: "raw" });
      },
      JSXExpressionContainer(node) {
        if (node.parent.type === "JSXAttribute") return;
        if (node.expression.type === "JSXEmptyExpression") return;
        if (rendersNumber(node.expression) && !insideFigure(node)) context.report({ node, messageId: "raw" });
      },
    };
  },
};
