// Compile the entire client. The three editable functions accept only scalar operations.
const ts = require("typescript");
const path = require("node:path");
const root = process.argv[2];
const stop = message => { console.log(message); process.exit(2); };
const operators = new Set(["+", "-", "*", "/", "%", ">", ">=", "<", "<=", "==", "===", "!=", "!==", "&&", "||", "??"]);
function verify(file) {
  if (file.statements.length !== 1 || !ts.isFunctionDeclaration(file.statements[0])) stop("function required");
  const fn = file.statements[0];
  const names = new Set(fn.parameters.map(p => p.name.text));
  function visit(n) {
    if (ts.isBlock(n) || ts.isIfStatement(n) || ts.isReturnStatement(n) ||
        ts.isParenthesizedExpression(n) || ts.isConditionalExpression(n)) {
      ts.forEachChild(n, visit);
    } else if (ts.isBinaryExpression(n) && operators.has(n.operatorToken.getText(file))) {
      visit(n.left);
      visit(n.right);
    } else if (ts.isPrefixUnaryExpression(n) && [ts.SyntaxKind.ExclamationToken, ts.SyntaxKind.MinusToken].includes(n.operator)) {
      visit(n.operand);
    } else if (ts.isVariableStatement(n) && (n.declarationList.flags & ts.NodeFlags.Const)) {
      for (const d of n.declarationList.declarations) {
        if (!ts.isIdentifier(d.name) || !d.initializer) stop("expected local constant");
        visit(d.initializer);
        names.add(d.name.text);
      }
    } else if (ts.isIdentifier(n) && names.has(n.text)) {
      return;
    } else if (!ts.isNumericLiteral(n) && ![ts.SyntaxKind.NullKeyword, ts.SyntaxKind.TrueKeyword,
               ts.SyntaxKind.FalseKeyword, ts.SyntaxKind.QuestionToken, ts.SyntaxKind.ColonToken].includes(n.kind)) {
      stop("unsupported TypeScript " + ts.SyntaxKind[n.kind]);
    }
  }
  if (!fn.body || file.text.includes("//") || file.text.includes("/*")) stop("no directives or comments");
  visit(fn.body);
}
const settings = ts.readConfigFile(path.join(root, "tsconfig.json"), ts.sys.readFile);
const config = ts.parseJsonConfigFileContent(settings.config, ts.sys, root);
const program = ts.createProgram(config.fileNames, config.options);
for (const name of ["night", "resume", "badge"]) verify(program.getSourceFile(path.join(root, name + ".ts")));
const diagnostics = ts.getPreEmitDiagnostics(program);
if (diagnostics.length) stop("TS" + diagnostics[0].code);
if (program.emit().emitSkipped) stop("no emit");
