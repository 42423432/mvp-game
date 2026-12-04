// Composition entry. Features can be mounted and disposed independently.
import { createGame } from './app/create-game.js';
export { createGame } from './app/create-game.js';
export const game=createGame();
export const store=game.store;
export const controls=game.controls;
export const cameraGesture=game.camera;
