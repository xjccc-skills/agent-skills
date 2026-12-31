// Only isolated scalar function bodies are editable. Compile every caller under strict mode.
const ts = require("typescript");
const path = require("node:path");
const root = process.argv[2];
const expanded = process.argv[3] === "--expanded";
// Permit assignments only to scalar parameters of a checked function.
const localAssignment = expanded && process.argv[4] === "--scalar-parameter-assignment";
const declarations = ts.NodeFlags.Const | (expanded ? ts.NodeFlags.Let : 0);
const fail = message => { console.log(message); process.exit(2); };
const operators = new Set(["+", "-", "*", "/", "%", ">", ">=", "<", "<=", "==", "===", "!=", "!==", "&&", "||", "??"]);
const leaves = new Set([ts.SyntaxKind.NullKeyword, ts.SyntaxKind.TrueKeyword, ts.SyntaxKind.FalseKeyword,
  ts.SyntaxKind.QuestionToken, ts.SyntaxKind.ColonToken, ts.SyntaxKind.NumericLiteral]);
function check(file) {
  const fn = file.statements[0];
  if (file.statements.length !== 1 || !ts.isFunctionDeclaration(fn) || !fn.body ||
      /\/\/|\/\*/.test(file.text)) fail("expected one function without comments");
  const parameters = new Set(fn.parameters.map(p => p.name.text));
  const names = new Set(parameters);
  function visit(n) {
    if (leaves.has(n.kind) || (ts.isIdentifier(n) && names.has(n.text))) return;
    if (ts.isBlock(n) || ts.isIfStatement(n) || ts.isReturnStatement(n) ||
        ts.isParenthesizedExpression(n) || ts.isConditionalExpression(n)) {
      ts.forEachChild(n, visit);
    } else if (localAssignment && ts.isExpressionStatement(n) && ts.isBinaryExpression(n.expression)
        && n.expression.operatorToken.kind === ts.SyntaxKind.EqualsToken
        && ts.isIdentifier(n.expression.left) && parameters.has(n.expression.left.text)) {
      visit(n.expression.right);
    } else if (ts.isBinaryExpression(n) && operators.has(n.operatorToken.getText(file))) {
      visit(n.left);
      visit(n.right);
    } else if (ts.isPrefixUnaryExpression(n) && [ts.SyntaxKind.ExclamationToken, ts.SyntaxKind.MinusToken].includes(n.operator)) {
      visit(n.operand);
    } else if (expanded && ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression)
        && ts.isIdentifier(n.expression.expression) && n.expression.expression.text === "Math"
        && ["min", "max", "ceil", "floor", "abs"].includes(n.expression.name.text)
        && n.arguments.length > 0 && n.arguments.length <= 8 && !n.typeArguments) {
      for (const arg of n.arguments) visit(arg);
    } else if (ts.isVariableStatement(n) && (n.declarationList.flags & declarations)) {
      for (const d of n.declarationList.declarations) {
        if (!ts.isIdentifier(d.name) || !d.initializer || d.name.text === "Math" || d.type) fail("expected inferred local constant");
        visit(d.initializer);
        names.add(d.name.text);
      }
    } else fail("unsupported TypeScript " + ts.SyntaxKind[n.kind]);
  }
  visit(fn.body);
}
const settings = ts.readConfigFile(path.join(root, "tsconfig.json"), ts.sys.readFile);
const config = ts.parseJsonConfigFileContent(settings.config, ts.sys, root);
const program = ts.createProgram(config.fileNames, config.options);
for (const name of ["copies", "sheets", "ink", "queueable", "room", "submit", "publish"]) check(program.getSourceFile(path.join(root, name + ".ts")));
const errors = ts.getPreEmitDiagnostics(program);
if (errors.length) fail("TS" + errors[0].code);
const checker = program.getTypeChecker();
const alias = program.getSourceFile(path.join(root, "Delay.ts")).statements[0];
const declared = checker.getTypeFromTypeNode(alias.type);
const allowed = {};
for (const [kind, type] of Object.entries({
  number: checker.getNumberType(), null: checker.getNullType(), undefined: checker.getUndefinedType()
})) allowed[kind] = checker.isTypeAssignableTo(type, declared);
console.log(JSON.stringify(allowed));
if (program.emit().emitSkipped) fail("emit failed");
