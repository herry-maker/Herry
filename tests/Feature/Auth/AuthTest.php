<?php

namespace Tests\Feature\Auth;

use App\Models\User;
use Illuminate\Auth\Notifications\VerifyEmail;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Notification;
use Illuminate\Support\Facades\Password;
use Illuminate\Support\Facades\URL;
use Laravel\Sanctum\PersonalAccessToken;
use Tests\TestCase;

class AuthTest extends TestCase
{
    use RefreshDatabase;

    // -----------------------------------------------------------------------
    // Registration
    // -----------------------------------------------------------------------

    public function test_user_can_register(): void
    {
        Notification::fake();

        $response = $this->postJson('/api/auth/register', [
            'name'                  => 'Alice Smith',
            'email'                 => 'alice@example.com',
            'password'              => 'Secret1pass',
            'password_confirmation' => 'Secret1pass',
        ]);

        $response->assertStatus(201)
            ->assertJsonStructure(['message', 'user', 'token', 'type'])
            ->assertJsonPath('type', 'Bearer');

        $this->assertDatabaseHas('users', ['email' => 'alice@example.com']);

        // Password must be hashed, never stored as plaintext.
        $user = User::where('email', 'alice@example.com')->first();
        $this->assertTrue(Hash::check('Secret1pass', $user->password));
        $this->assertNotEquals('Secret1pass', $user->password);
    }

    public function test_register_sends_email_verification_notification(): void
    {
        Notification::fake();

        $this->postJson('/api/auth/register', [
            'name'                  => 'Frank',
            'email'                 => 'frank@example.com',
            'password'              => 'Secret1pass',
            'password_confirmation' => 'Secret1pass',
        ])->assertStatus(201);

        $user = User::where('email', 'frank@example.com')->first();
        Notification::assertSentTo($user, VerifyEmail::class);
    }

    public function test_register_returns_a_working_token(): void
    {
        $response = $this->postJson('/api/auth/register', [
            'name'                  => 'Bob',
            'email'                 => 'bob@example.com',
            'password'              => 'Secret1pass',
            'password_confirmation' => 'Secret1pass',
        ]);

        $token = $response->json('token');
        $this->assertNotEmpty($token);

        // The token must work on a protected route.
        $this->getJson('/api/auth/me', ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('user.email', 'bob@example.com');
    }

    public function test_register_validates_required_fields(): void
    {
        $this->postJson('/api/auth/register', [])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['name', 'email', 'password']);
    }

    public function test_register_rejects_duplicate_email(): void
    {
        User::factory()->create(['email' => 'dup@example.com']);

        $this->postJson('/api/auth/register', [
            'name'                  => 'Another',
            'email'                 => 'dup@example.com',
            'password'              => 'Secret1pass',
            'password_confirmation' => 'Secret1pass',
        ])->assertUnprocessable()
            ->assertJsonValidationErrors(['email']);
    }

    public function test_register_rejects_mismatched_password_confirmation(): void
    {
        $this->postJson('/api/auth/register', [
            'name'                  => 'Charlie',
            'email'                 => 'charlie@example.com',
            'password'              => 'Secret1pass',
            'password_confirmation' => 'DifferentPass1',
        ])->assertUnprocessable()
            ->assertJsonValidationErrors(['password']);
    }

    public function test_register_rejects_weak_password(): void
    {
        $this->postJson('/api/auth/register', [
            'name'                  => 'Dan',
            'email'                 => 'dan@example.com',
            'password'              => 'weak',
            'password_confirmation' => 'weak',
        ])->assertUnprocessable()
            ->assertJsonValidationErrors(['password']);
    }

    // -----------------------------------------------------------------------
    // Login
    // -----------------------------------------------------------------------

    public function test_user_can_login(): void
    {
        $user = User::factory()->create(['password' => 'Secret1pass']);

        $response = $this->postJson('/api/auth/login', [
            'email'    => $user->email,
            'password' => 'Secret1pass',
        ]);

        $response->assertOk()
            ->assertJsonStructure(['message', 'user', 'token', 'type'])
            ->assertJsonPath('type', 'Bearer');
    }

    public function test_login_returns_a_working_token(): void
    {
        $user = User::factory()->create(['password' => 'Secret1pass']);

        $token = $this->postJson('/api/auth/login', [
            'email'    => $user->email,
            'password' => 'Secret1pass',
        ])->json('token');

        $this->getJson('/api/auth/me', ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('user.id', $user->id);
    }

    public function test_login_rejects_wrong_password(): void
    {
        $user = User::factory()->create(['password' => 'Secret1pass']);

        $this->postJson('/api/auth/login', [
            'email'    => $user->email,
            'password' => 'WrongPass1',
        ])->assertUnauthorized()
            ->assertJsonPath('message', 'Invalid credentials.');
    }

    public function test_login_rejects_unknown_email(): void
    {
        $this->postJson('/api/auth/login', [
            'email'    => 'ghost@example.com',
            'password' => 'Secret1pass',
        ])->assertUnauthorized()
            ->assertJsonPath('message', 'Invalid credentials.');
    }

    public function test_login_validates_required_fields(): void
    {
        $this->postJson('/api/auth/login', [])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['email', 'password']);
    }

    // -----------------------------------------------------------------------
    // Logout
    // -----------------------------------------------------------------------

    public function test_user_can_logout(): void
    {
        $user        = User::factory()->create();
        $tokenResult = $user->createToken('test');
        $tokenId     = $tokenResult->accessToken->id;
        $plainToken  = $tokenResult->plainTextToken;

        $this->postJson('/api/auth/logout', [], ['Authorization' => "Bearer $plainToken"])
            ->assertOk()
            ->assertJsonPath('message', 'Logged out successfully.');

        // Token row must be deleted from the database.
        $this->assertDatabaseMissing('personal_access_tokens', ['id' => $tokenId]);
    }

    public function test_logout_requires_authentication(): void
    {
        $this->postJson('/api/auth/logout')->assertUnauthorized();
    }

    public function test_logout_all_revokes_every_token(): void
    {
        $user = User::factory()->create();
        $user->createToken('t1');
        $user->createToken('t2');

        $this->postJson('/api/auth/logout-all', [], ['Authorization' => "Bearer {$user->createToken('t3')->plainTextToken}"])
            ->assertOk();

        // All token rows must be gone.
        $this->assertDatabaseCount('personal_access_tokens', 0);
    }

    // -----------------------------------------------------------------------
    // Me / Profile
    // -----------------------------------------------------------------------

    public function test_me_returns_authenticated_user(): void
    {
        $user  = User::factory()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->getJson('/api/auth/me', ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('user.id', $user->id)
            ->assertJsonPath('user.email', $user->email);
    }

    public function test_me_requires_authentication(): void
    {
        $this->getJson('/api/auth/me')->assertUnauthorized();
    }

    public function test_user_can_update_profile(): void
    {
        $user  = User::factory()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->putJson('/api/auth/me', ['name' => 'New Name'], ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('user.name', 'New Name');
    }

    public function test_profile_update_rejects_duplicate_email(): void
    {
        $other = User::factory()->create(['email' => 'taken@example.com']);
        $user  = User::factory()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->putJson('/api/auth/me', ['email' => 'taken@example.com'], ['Authorization' => "Bearer $token"])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['email']);
    }

    // -----------------------------------------------------------------------
    // Change Password
    // -----------------------------------------------------------------------

    public function test_user_can_change_password(): void
    {
        $user  = User::factory()->create(['password' => 'OldPass1']);
        $token = $user->createToken('test')->plainTextToken;

        $this->putJson('/api/auth/password', [
            'current_password'          => 'OldPass1',
            'new_password'              => 'NewPass2pass',
            'new_password_confirmation' => 'NewPass2pass',
        ], ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('message', 'Password changed successfully.');

        $this->assertTrue(Hash::check('NewPass2pass', $user->fresh()->password));
    }

    public function test_change_password_rejects_wrong_current_password(): void
    {
        $user  = User::factory()->create(['password' => 'OldPass1']);
        $token = $user->createToken('test')->plainTextToken;

        $this->putJson('/api/auth/password', [
            'current_password'          => 'WrongOld1',
            'new_password'              => 'NewPass2pass',
            'new_password_confirmation' => 'NewPass2pass',
        ], ['Authorization' => "Bearer $token"])
            ->assertUnprocessable()
            ->assertJsonPath('message', 'Current password is incorrect.');
    }

    public function test_change_password_revokes_other_tokens(): void
    {
        $user        = User::factory()->create(['password' => 'OldPass1']);
        $activeResult = $user->createToken('active');
        $otherResult  = $user->createToken('other');
        $activeToken  = $activeResult->plainTextToken;
        $otherId      = $otherResult->accessToken->id;

        $this->putJson('/api/auth/password', [
            'current_password'          => 'OldPass1',
            'new_password'              => 'NewPass2pass',
            'new_password_confirmation' => 'NewPass2pass',
        ], ['Authorization' => "Bearer $activeToken"])
            ->assertOk();

        // Other token row must be deleted.
        $this->assertDatabaseMissing('personal_access_tokens', ['id' => $otherId]);
        // Active token row must still exist.
        $this->assertDatabaseHas('personal_access_tokens', ['id' => $activeResult->accessToken->id]);
    }

    public function test_change_password_rejects_same_as_current(): void
    {
        $user  = User::factory()->create(['password' => 'OldPass1']);
        $token = $user->createToken('test')->plainTextToken;

        $this->putJson('/api/auth/password', [
            'current_password'          => 'OldPass1',
            'new_password'              => 'OldPass1',
            'new_password_confirmation' => 'OldPass1',
        ], ['Authorization' => "Bearer $token"])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['new_password']);
    }

    // -----------------------------------------------------------------------
    // Token Refresh
    // -----------------------------------------------------------------------

    public function test_user_can_refresh_token(): void
    {
        $user        = User::factory()->create();
        $oldResult   = $user->createToken('test');
        $oldToken    = $oldResult->plainTextToken;
        $oldTokenId  = $oldResult->accessToken->id;

        $response = $this->postJson('/api/auth/refresh', [], ['Authorization' => "Bearer $oldToken"]);
        $response->assertOk()->assertJsonStructure(['token']);

        $newToken = $response->json('token');
        $this->assertNotEmpty($newToken);
        $this->assertNotEquals($oldToken, $newToken);

        // Old token row must be deleted from the database.
        $this->assertDatabaseMissing('personal_access_tokens', ['id' => $oldTokenId]);

        // New token must exist in the database.
        $this->assertSame(1, PersonalAccessToken::where('tokenable_id', $user->id)->count());
    }

    // -----------------------------------------------------------------------
    // Password not leaked in response
    // -----------------------------------------------------------------------

    public function test_password_not_returned_in_register_response(): void
    {
        $response = $this->postJson('/api/auth/register', [
            'name'                  => 'Eve',
            'email'                 => 'eve@example.com',
            'password'              => 'Secret1pass',
            'password_confirmation' => 'Secret1pass',
        ]);

        $this->assertArrayNotHasKey('password', $response->json('user') ?? []);
    }

    public function test_password_not_returned_in_login_response(): void
    {
        $user = User::factory()->create(['password' => 'Secret1pass']);

        $response = $this->postJson('/api/auth/login', [
            'email'    => $user->email,
            'password' => 'Secret1pass',
        ]);

        $this->assertArrayNotHasKey('password', $response->json('user') ?? []);
    }

    // -----------------------------------------------------------------------
    // Password Reset
    // -----------------------------------------------------------------------

    public function test_forgot_password_always_returns_ok_for_real_email(): void
    {
        $user = User::factory()->create();

        $this->postJson('/api/auth/forgot-password', ['email' => $user->email])
            ->assertOk();
    }

    public function test_forgot_password_returns_ok_for_unknown_email(): void
    {
        // Must not reveal whether the address is registered (user enumeration prevention).
        $this->postJson('/api/auth/forgot-password', ['email' => 'ghost@example.com'])
            ->assertOk();
    }

    public function test_forgot_password_validates_email_format(): void
    {
        $this->postJson('/api/auth/forgot-password', ['email' => 'not-an-email'])
            ->assertUnprocessable()
            ->assertJsonValidationErrors(['email']);
    }

    public function test_user_can_reset_password(): void
    {
        $user  = User::factory()->create();
        $token = Password::broker()->createToken($user);

        $this->postJson('/api/auth/reset-password', [
            'token'                 => $token,
            'email'                 => $user->email,
            'password'              => 'NewPass2pass',
            'password_confirmation' => 'NewPass2pass',
        ])->assertOk();

        $this->assertTrue(Hash::check('NewPass2pass', $user->fresh()->password));
    }

    public function test_password_reset_revokes_all_tokens(): void
    {
        $user  = User::factory()->create();
        $user->createToken('t1');
        $user->createToken('t2');
        $token = Password::broker()->createToken($user);

        $this->postJson('/api/auth/reset-password', [
            'token'                 => $token,
            'email'                 => $user->email,
            'password'              => 'NewPass2pass',
            'password_confirmation' => 'NewPass2pass',
        ])->assertOk();

        $this->assertDatabaseCount('personal_access_tokens', 0);
    }

    public function test_reset_password_rejects_invalid_token(): void
    {
        $user = User::factory()->create();

        $this->postJson('/api/auth/reset-password', [
            'token'                 => 'invalid-token',
            'email'                 => $user->email,
            'password'              => 'NewPass2pass',
            'password_confirmation' => 'NewPass2pass',
        ])->assertUnprocessable();
    }

    // -----------------------------------------------------------------------
    // Email Verification
    // -----------------------------------------------------------------------

    public function test_user_can_verify_email(): void
    {
        $user  = User::factory()->unverified()->create();
        $token = $user->createToken('test')->plainTextToken;

        $url = URL::temporarySignedRoute(
            'verification.verify',
            now()->addMinutes(60),
            ['id' => $user->id, 'hash' => sha1($user->email)],
        );

        $this->postJson($url, [], ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('message', 'Email verified successfully.');

        $this->assertNotNull($user->fresh()->email_verified_at);
    }

    public function test_verify_email_rejects_invalid_signature(): void
    {
        $user  = User::factory()->unverified()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->postJson(
            "/api/auth/email/verify/{$user->id}/badhash",
            [],
            ['Authorization' => "Bearer $token"],
        )->assertForbidden();
    }

    public function test_verify_email_returns_ok_when_already_verified(): void
    {
        $user  = User::factory()->create(); // factory sets email_verified_at by default
        $token = $user->createToken('test')->plainTextToken;

        $url = URL::temporarySignedRoute(
            'verification.verify',
            now()->addMinutes(60),
            ['id' => $user->id, 'hash' => sha1($user->email)],
        );

        $this->postJson($url, [], ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('message', 'Email already verified.');
    }

    public function test_resend_verification_sends_notification(): void
    {
        Notification::fake();

        $user  = User::factory()->unverified()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->postJson('/api/auth/email/resend', [], ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('message', 'Verification link sent.');

        Notification::assertSentTo($user, VerifyEmail::class);
    }

    public function test_resend_verification_returns_message_when_already_verified(): void
    {
        $user  = User::factory()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->postJson('/api/auth/email/resend', [], ['Authorization' => "Bearer $token"])
            ->assertOk()
            ->assertJsonPath('message', 'Email already verified.');
    }

    // -----------------------------------------------------------------------
    // Profile update — email change resets verification
    // -----------------------------------------------------------------------

    public function test_email_change_resets_verified_status(): void
    {
        $user  = User::factory()->create(); // verified by default
        $token = $user->createToken('test')->plainTextToken;

        $this->assertNotNull($user->email_verified_at);

        $this->putJson(
            '/api/auth/me',
            ['email' => 'newemail@example.com'],
            ['Authorization' => "Bearer $token"],
        )->assertOk();

        $this->assertNull($user->fresh()->email_verified_at);
    }

    public function test_name_change_preserves_verified_status(): void
    {
        $user  = User::factory()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->putJson(
            '/api/auth/me',
            ['name' => 'New Name'],
            ['Authorization' => "Bearer $token"],
        )->assertOk();

        $this->assertNotNull($user->fresh()->email_verified_at);
    }

    // -----------------------------------------------------------------------
    // Token management
    // -----------------------------------------------------------------------

    public function test_tokens_lists_active_sessions(): void
    {
        $user  = User::factory()->create();
        $user->createToken('device-a');
        $tokenB = $user->createToken('device-b')->plainTextToken;

        $response = $this->getJson('/api/auth/tokens', ['Authorization' => "Bearer $tokenB"]);

        $response->assertOk()->assertJsonStructure(['tokens']);
        $this->assertCount(2, $response->json('tokens'));
    }

    public function test_tokens_marks_current_token(): void
    {
        $user  = User::factory()->create();
        $tokenResult = $user->createToken('my-device');
        $plain = $tokenResult->plainTextToken;

        $tokens = $this->getJson('/api/auth/tokens', ['Authorization' => "Bearer $plain"])
            ->assertOk()
            ->json('tokens');

        $current = collect($tokens)->firstWhere('current', true);
        $this->assertNotNull($current);
        $this->assertSame($tokenResult->accessToken->id, $current['id']);
    }

    public function test_tokens_requires_authentication(): void
    {
        $this->getJson('/api/auth/tokens')->assertUnauthorized();
    }

    public function test_revoke_token_deletes_specific_token(): void
    {
        $user    = User::factory()->create();
        $active  = $user->createToken('active')->plainTextToken;
        $other   = $user->createToken('other');
        $otherId = $other->accessToken->id;

        $this->deleteJson("/api/auth/tokens/$otherId", [], ['Authorization' => "Bearer $active"])
            ->assertOk()
            ->assertJsonPath('message', 'Token revoked.');

        $this->assertDatabaseMissing('personal_access_tokens', ['id' => $otherId]);
    }

    public function test_revoke_token_returns_404_for_unknown_id(): void
    {
        $user  = User::factory()->create();
        $token = $user->createToken('test')->plainTextToken;

        $this->deleteJson('/api/auth/tokens/99999', [], ['Authorization' => "Bearer $token"])
            ->assertNotFound()
            ->assertJsonPath('message', 'Token not found.');
    }

    public function test_revoke_token_cannot_access_other_users_tokens(): void
    {
        $user1  = User::factory()->create();
        $user2  = User::factory()->create();
        $tokenU1 = $user1->createToken('u1-token')->plainTextToken;
        $tokenU2 = $user2->createToken('u2-token');
        $u2TokenId = $tokenU2->accessToken->id;

        // user1 tries to revoke user2's token — should get 404, not 403.
        $this->deleteJson("/api/auth/tokens/$u2TokenId", [], ['Authorization' => "Bearer $tokenU1"])
            ->assertNotFound();

        // user2's token must still exist.
        $this->assertDatabaseHas('personal_access_tokens', ['id' => $u2TokenId]);
    }

    public function test_revoke_token_requires_authentication(): void
    {
        $this->deleteJson('/api/auth/tokens/1')->assertUnauthorized();
    }

    public function test_unauthenticated_api_request_without_accept_header_returns_401_json(): void
    {
        $this->get('/api/auth/me')
            ->assertUnauthorized()
            ->assertHeader('Content-Type', 'application/json');
    }
}
