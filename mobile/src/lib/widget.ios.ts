import { ExtensionStorage } from '@bacons/apple-targets';

import { API_URL } from '@/lib/api';
import type { WidgetState } from '@/lib/widget';

// The app group in app.json, which the widget reads (targets/widget/Model.swift)
const storage = new ExtensionStorage('group.com.waitwise.app');

/** Give the home screen widget what it needs and reload it. Does nothing in Expo Go. */
export function updateWidget(state: WidgetState) {
  storage.set('state', JSON.stringify({ apiUrl: API_URL, ...state }));
  ExtensionStorage.reloadWidget('arrivals');
}
