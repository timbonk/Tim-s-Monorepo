import actionSlice, { ActionState } from './actionSlice';
import knowledgeBaseSlice, { KnowledgeBaseState } from './knowledgeBaseSlice';
import playgroundSlice, { PlaygroundState } from './playgroundSlice';
import { combineReducers } from '@reduxjs/toolkit';
import { configureStore } from '@reduxjs/toolkit';
import { persistStore, persistReducer } from 'redux-persist';
import storage from 'redux-persist/lib/storage';

const persistConfig = {
  key: 'root',
  storage,
  whitelist: ['knowledge_base'],
};

const rootReducer = combineReducers({
  agents: playgroundSlice,
  knowledge_base: knowledgeBaseSlice,
  action: actionSlice,
});

const persistedReducer = persistReducer(persistConfig, rootReducer);

export type RootState = {
  agents: PlaygroundState;
  knowledge_base: KnowledgeBaseState;
  action: ActionState;
};

export const store = configureStore({
  reducer: persistedReducer,
  middleware: (getDefaultMiddleware) =>
    getDefaultMiddleware({
      serializableCheck: {
        ignoredActions: ['persist/PERSIST', 'persist/REHYDRATE'],
      },
    }),
});

export const persistor = persistStore(store);
export type AppDispatch = typeof store.dispatch;
export default rootReducer;
