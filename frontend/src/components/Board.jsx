import { Chessboard } from "react-chessboard";

// The board knows no chess rules: it sends the move and draws whatever FEN the server returns.
export default function Board({ fen, orientation, draggable, onMove }) {
  function onPieceDrop({ piece, sourceSquare, targetSquare }) {
    if (!targetSquare) return false;
    const rank = targetSquare[1];
    const promotes = (piece.pieceType === "wP" && rank === "8") || (piece.pieceType === "bP" && rank === "1");
    onMove(sourceSquare + targetSquare + (promotes ? "q" : ""));
    return true;
  }

  return (
    <Chessboard
      options={{
        position: fen,
        boardOrientation: orientation,
        allowDragging: draggable,
        canDragPiece: ({ piece }) => piece.pieceType[0] === orientation[0],
        onPieceDrop,
      }}
    />
  );
}
